"""Independent asynchronous HTTP client for the LRCLIB API."""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from email.utils import parsedate_to_datetime
from typing import Any

import httpx

from lyrix.core.constants import APP_DISPLAY_NAME, APP_VERSION
from lyrix.core.logging_config import get_logger

logger = get_logger(__name__)

DEFAULT_BASE_URL: str = "https://lrclib.net"
DEFAULT_TIMEOUT_SECONDS: float = 10.0
DEFAULT_RATE_LIMIT_FALLBACK_SECONDS: float = 60.0
DEFAULT_USER_AGENT: str = (
    f"{APP_DISPLAY_NAME}/{APP_VERSION} (Windows Desktop Lyrics Overlay)"
)


class LrcLibError(Exception):
    """Base exception for LRCLIB client failures."""


class LrcLibTimeoutError(LrcLibError):
    """Raised when an LRCLIB HTTP request times out."""


class LrcLibHttpError(LrcLibError):
    """Raised on unexpected non-2xx HTTP responses from LRCLIB."""

    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code


class LrcLibRateLimitError(LrcLibHttpError):
    """Raised when LRCLIB responds with HTTP 429 Too Many Requests."""

    def __init__(self, retry_after_seconds: float, message: str | None = None) -> None:
        detail = message or f"Rate limited by LRCLIB; retry after {retry_after_seconds:.0f}s."
        super().__init__(status_code=429, message=detail)
        self.retry_after_seconds = retry_after_seconds


def parse_retry_after(header_value: str | None, default_seconds: float = DEFAULT_RATE_LIMIT_FALLBACK_SECONDS) -> float:
    """Parse an HTTP ``Retry-After`` header (integer seconds or HTTP-date)."""
    if not header_value or not header_value.strip():
        return default_seconds

    stripped = header_value.strip()
    try:
        seconds = float(stripped)
        return max(0.0, seconds)
    except ValueError:
        pass

    try:
        target_dt = parsedate_to_datetime(stripped)
        delta = target_dt.timestamp() - time.time()
        return max(0.0, delta)
    except (TypeError, ValueError):
        return default_seconds


_NOISE_PREFIX_RE = re.compile(
    r"^\s*(?:full\s+video|official\s+(?:music\s+)?video|lyric\s+video|official\s+audio|lyrics?|audio)\s*:\s*",
    re.IGNORECASE,
)
_NOISE_BRACKET_RE = re.compile(
    r"\s*[\(\[]"
    r"[^)\]]*(?:official\s*(?:music\s*)?(?:video|audio)|lyric\s*video|lyrics?|visualizer|audio|hd|4k|8k|remaster(?:ed)?|explicit|clean|use\s+headphones|sped\s+up|slowed(?:\s*\+\s*reverb)?)"
    r"[^)\]]*[\)\]]",
    re.IGNORECASE,
)
_ANY_BRACKET_SUFFIX_RE = re.compile(r"\s*[\(\[][^)\]]*[\)\]]\s*$")
_FEAT_RE = re.compile(r"\s*[\(\[]?\b(?:feat\.?|ft\.?)\s+[^)\]|]+[\)\]]?", re.IGNORECASE)
_SEPARATOR_RE = re.compile(r"\s+[-–—]\s+")


def _strip_video_noise(title: str, strip_all_brackets: bool = False) -> str:
    """Remove common YouTube/browser media title suffixes and pipe metadata."""
    cleaned = _NOISE_PREFIX_RE.sub("", title.strip())
    if "|" in cleaned:
        cleaned = cleaned.split("|", 1)[0].strip()
    cleaned = _NOISE_BRACKET_RE.sub("", cleaned)
    cleaned = _FEAT_RE.sub("", cleaned)
    if strip_all_brackets:
        while True:
            updated = _ANY_BRACKET_SUFFIX_RE.sub("", cleaned).strip()
            if updated == cleaned:
                break
            cleaned = updated
    return re.sub(r"\s+", " ", cleaned).strip(" -–—|")


def build_fallback_queries(
    track_name: str,
    artist_name: str = "",
) -> list[tuple[str, str]]:
    """Generate ordered ``(track_name, artist_name)`` fallback queries for noisy media titles.

    Handles browser/YouTube GSMTC titles such as ``"Artist - Song (Official Audio)"``
    paired with channel names like ``"artistVEVO"``.
    """
    raw_track = track_name.strip()
    raw_artist = artist_name.strip()
    queries: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = {(raw_track.casefold(), raw_artist.casefold())}

    def _add(t: str, a: str) -> None:
        t_clean = t.strip()
        a_clean = a.strip()
        if not t_clean:
            return
        key = (t_clean.casefold(), a_clean.casefold())
        if key not in seen:
            seen.add(key)
            queries.append((t_clean, a_clean))

    for strip_all in (False, True):
        cleaned = _strip_video_noise(raw_track, strip_all_brackets=strip_all)
        if not cleaned:
            continue

        # 1. If the title follows "Artist - Song", split and prioritize parsed artist + song.
        parts = _SEPARATOR_RE.split(cleaned, maxsplit=1)
        if len(parts) == 2 and parts[0].strip() and parts[1].strip():
            parsed_artist, parsed_track = parts[0].strip(), parts[1].strip()
            _add(parsed_track, parsed_artist)
            _add(parsed_track, raw_artist)
            _add(parsed_track, "")

        # 2. Try cleaned title with the original artist, then without artist filter.
        _add(cleaned, raw_artist)
        _add(cleaned, "")

    return queries


def select_best_search_match(
    candidates: list[dict[str, Any]],
    track_name: str,
    artist_name: str = "",
    album_name: str = "",
    duration_seconds: float | None = None,
) -> dict[str, Any] | None:
    """Select the most relevant LRCLIB search candidate deterministically."""
    if not candidates:
        return None

    target_title = track_name.strip().casefold()
    target_artist = artist_name.strip().casefold()
    target_album = album_name.strip().casefold()

    def _score(record: dict[str, Any]) -> tuple[int, int, int, int, float]:
        rec_title = str(record.get("trackName") or record.get("name") or "").strip().casefold()
        rec_artist = str(record.get("artistName") or "").strip().casefold()
        rec_album = str(record.get("albumName") or "").strip().casefold()

        title_match = int(rec_title == target_title)
        artist_match = int(bool(target_artist) and rec_artist == target_artist)
        album_match = int(bool(target_album) and rec_album == target_album)

        # Prefer richer genuine timing data when metadata matches equally well.
        has_word = bool(record.get("hasWordSync") and record.get("lyricsfile"))
        has_synced = bool(record.get("syncedLyrics"))
        has_plain = bool(record.get("plainLyrics"))
        sync_rank = 3 if has_word else (2 if has_synced else (1 if has_plain else 0))

        rec_duration = record.get("duration")
        if (
            duration_seconds is not None
            and isinstance(rec_duration, (int, float))
            and not isinstance(rec_duration, bool)
        ):
            duration_closeness = -abs(float(rec_duration) - duration_seconds)
        else:
            duration_closeness = -9999.0

        return (title_match, artist_match, album_match, sync_rank, duration_closeness)

    return max(candidates, key=_score)


class LrcLibClient:
    """Async client for querying LRCLIB ``/api/get`` and ``/api/search`` endpoints."""

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        user_agent: str = DEFAULT_USER_AGENT,
        transport: httpx.AsyncBaseTransport | None = None,
        monotonic_clock: Callable[[], float] | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds
        self._user_agent = user_agent
        self._transport = transport
        self._clock: Callable[[], float] = monotonic_clock or time.monotonic
        self._retry_after_until: float = 0.0
        self._client: httpx.AsyncClient | None = None

    @property
    def retry_after_remaining(self) -> float:
        """Seconds remaining before rate-limit cooldown expires."""
        return max(0.0, self._retry_after_until - self._clock())

    @property
    def is_rate_limited(self) -> bool:
        """Return True if the client is currently honoring a 429 cooldown."""
        return self.retry_after_remaining > 0.0

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self._base_url,
                timeout=self._timeout,
                headers={"User-Agent": self._user_agent},
                transport=self._transport,
            )
        return self._client

    async def get_lyrics(
        self,
        track_name: str,
        artist_name: str,
        album_name: str | None = None,
        duration_seconds: float | None = None,
    ) -> dict[str, Any] | None:
        """Fetch an exact track record via ``GET /api/get``.

        Returns ``None`` if LRCLIB responds with 404 Not Found.
        """
        params: dict[str, str | int] = {
            "track_name": track_name.strip(),
            "artist_name": artist_name.strip(),
        }
        if album_name and album_name.strip():
            params["album_name"] = album_name.strip()
        if duration_seconds is not None:
            rounded_duration = round(duration_seconds)
            # LRCLIB /api/get validates duration strictly between 1 and 3600 seconds.
            if 1 <= rounded_duration <= 3600:
                params["duration"] = rounded_duration
            else:
                logger.debug(
                    "Skipping duration filter (%ss) for /api/get: outside LRCLIB 1..3600s range.",
                    rounded_duration,
                )
                return None

        payload = await self._request_json("/api/get", params=params, allow_404=True)
        return payload if isinstance(payload, dict) else None

    async def search_lyrics(
        self,
        track_name: str,
        artist_name: str | None = None,
        album_name: str | None = None,
        duration_seconds: float | None = None,
    ) -> list[dict[str, Any]]:
        """Search LRCLIB via ``GET /api/search`` using available metadata."""
        params: dict[str, str] = {"track_name": track_name.strip()}
        if artist_name and artist_name.strip():
            params["artist_name"] = artist_name.strip()
        if album_name and album_name.strip():
            params["album_name"] = album_name.strip()

        payload = await self._request_json("/api/search", params=params, allow_404=True)
        if not isinstance(payload, list):
            return []
        return [item for item in payload if isinstance(item, dict)]

    async def find_best_match(
        self,
        track_name: str,
        artist_name: str = "",
        album_name: str | None = None,
        duration_seconds: float | None = None,
    ) -> dict[str, Any] | None:
        """Attempt exact ``/api/get`` lookup, falling back to ``/api/search``."""
        clean_track = track_name.strip()
        if not clean_track:
            return None
        clean_artist = artist_name.strip()
        clean_album = (album_name or "").strip()

        if clean_artist:
            exact = await self.get_lyrics(
                track_name=clean_track,
                artist_name=clean_artist,
                album_name=clean_album or None,
                duration_seconds=duration_seconds,
            )
            if exact is not None:
                return exact

        candidates = await self.search_lyrics(
            track_name=clean_track,
            artist_name=clean_artist or None,
            album_name=clean_album or None,
            duration_seconds=duration_seconds,
        )
        match = select_best_search_match(
            candidates,
            track_name=clean_track,
            artist_name=clean_artist,
            album_name=clean_album,
            duration_seconds=duration_seconds,
        )
        if match is not None:
            return match

        # Fallback for noisy browser/YouTube GSMTC titles (e.g. "Artist - Song (Official Audio)").
        for fb_track, fb_artist in build_fallback_queries(clean_track, clean_artist):
            if fb_artist:
                exact_fb = await self.get_lyrics(
                    track_name=fb_track,
                    artist_name=fb_artist,
                    album_name=None,
                    duration_seconds=duration_seconds,
                )
                if exact_fb is not None:
                    return exact_fb

            fb_candidates = await self.search_lyrics(
                track_name=fb_track,
                artist_name=fb_artist or None,
                album_name=None,
                duration_seconds=duration_seconds,
            )
            fb_match = select_best_search_match(
                fb_candidates,
                track_name=fb_track,
                artist_name=fb_artist,
                album_name="",
                duration_seconds=duration_seconds,
            )
            if fb_match is not None:
                return fb_match

        return None

    async def _request_json(
        self,
        path: str,
        params: dict[str, Any],
        allow_404: bool = False,
    ) -> Any:
        if self.is_rate_limited:
            remaining = self.retry_after_remaining
            raise LrcLibRateLimitError(
                retry_after_seconds=remaining,
                message=f"LRCLIB cooldown active; retry after {remaining:.0f}s.",
            )

        client = self._get_client()
        try:
            response = await client.get(path, params=params)
        except httpx.TimeoutException as exc:
            logger.warning("LRCLIB request timed out (%s): %s", path, exc)
            raise LrcLibTimeoutError(f"LRCLIB request timed out: {exc}") from exc
        except httpx.RequestError as exc:
            logger.warning("LRCLIB network error (%s): %s", path, exc)
            raise LrcLibError(f"LRCLIB network error: {exc}") from exc

        if response.status_code == 429:
            retry_after = parse_retry_after(response.headers.get("Retry-After"))
            self._retry_after_until = self._clock() + retry_after
            logger.warning(
                "LRCLIB rate limit (HTTP 429); honoring Retry-After=%.1fs", retry_after
            )
            raise LrcLibRateLimitError(retry_after_seconds=retry_after)

        if allow_404 and response.status_code == 404:
            return None

        if response.status_code >= 400:
            raise LrcLibHttpError(
                status_code=response.status_code,
                message=f"LRCLIB HTTP {response.status_code}: {response.text[:200]}",
            )

        try:
            return response.json()
        except ValueError as exc:
            raise LrcLibError(f"Invalid JSON returned by LRCLIB: {exc}") from exc

    async def aclose(self) -> None:
        """Close the underlying HTTP client connection pool."""
        if self._client is not None:
            await self._client.aclose()
            self._client = None
