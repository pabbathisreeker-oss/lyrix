"""Parser for standard line-synchronized LRC lyrics."""

from __future__ import annotations

import re

from lyrix.parsing.models import LyricLine, LyricsDocument, LyricsSyncType

# Matches [mm:ss], [mm:ss.xx], or [mm:ss.xxx]
_TIMESTAMP_RE = re.compile(r"\[(\d{1,3}):(\d{2})(?:\.(\d{1,3}))?\]")
# Matches metadata tags such as [ar:Artist], [ti:Title], [offset:250]
_METADATA_TAG_RE = re.compile(r"^\[([a-zA-Z]+):([^\]]*)\]\s*$")


def _parse_timestamp_ms(minutes: str, seconds: str, fraction: str | None) -> int:
    """Convert regex timestamp components into milliseconds."""
    base_ms = (int(minutes) * 60 + int(seconds)) * 1000
    if not fraction:
        return base_ms
    if len(fraction) == 1:
        return base_ms + int(fraction) * 100
    if len(fraction) == 2:
        return base_ms + int(fraction) * 10
    return base_ms + int(fraction[:3])


def parse_lrc_lyrics(
    lrc_text: str,
    title: str = "",
    artist: str = "",
    album: str = "",
    duration_seconds: float | None = None,
    source_id: int | None = None,
) -> LyricsDocument:
    """Parse standard line-synchronized LRC text into a ``LyricsDocument``.

    Always classifies valid timed LRC as ``LINE_SYNCED`` and never invents
    per-word timestamps.
    """
    normalized = lrc_text.replace("\r\n", "\n").replace("\r", "\n")
    offset_ms = 0
    extracted_title = title
    extracted_artist = artist
    extracted_album = album
    parsed_entries: list[tuple[int, str]] = []

    for raw_line in normalized.split("\n"):
        stripped = raw_line.strip()
        if not stripped:
            continue

        matches = list(_TIMESTAMP_RE.finditer(stripped))
        if not matches:
            meta_match = _METADATA_TAG_RE.match(stripped)
            if meta_match:
                tag = meta_match.group(1).lower()
                val = meta_match.group(2).strip()
                if tag == "offset":
                    try:
                        offset_ms = int(val)
                    except ValueError:
                        offset_ms = 0
                elif tag == "ti" and not extracted_title:
                    extracted_title = val
                elif tag == "ar" and not extracted_artist:
                    extracted_artist = val
                elif tag == "al" and not extracted_album:
                    extracted_album = val
            continue

        lyric_text = _TIMESTAMP_RE.sub("", stripped).strip()
        for match in matches:
            ts_ms = _parse_timestamp_ms(
                match.group(1), match.group(2), match.group(3)
            )
            adjusted_ms = max(0, ts_ms - offset_ms)
            parsed_entries.append((adjusted_ms, lyric_text))

    if not parsed_entries:
        return LyricsDocument(
            sync_type=LyricsSyncType.NONE,
            title=extracted_title,
            artist=extracted_artist,
            album=extracted_album,
            duration_seconds=duration_seconds,
            source_id=source_id,
            raw_synced_lrc=lrc_text,
        )

    parsed_entries.sort(key=lambda item: item[0])
    lines = tuple(
        LyricLine(text=text, start_ms=start_ms, end_ms=None, words=())
        for start_ms, text in parsed_entries
    )
    plain_fallback = "\n".join(line.text for line in lines if line.text)

    return LyricsDocument(
        sync_type=LyricsSyncType.LINE_SYNCED,
        lines=lines,
        plain_text=plain_fallback,
        title=extracted_title,
        artist=extracted_artist,
        album=extracted_album,
        duration_seconds=duration_seconds,
        source_id=source_id,
        raw_synced_lrc=lrc_text,
    )
