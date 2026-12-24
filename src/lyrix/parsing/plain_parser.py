"""Parser for plain unsynchronized lyrics text."""

from __future__ import annotations

from lyrix.parsing.models import LyricLine, LyricsDocument, LyricsSyncType


def parse_plain_lyrics(
    plain_text: str,
    title: str = "",
    artist: str = "",
    album: str = "",
    duration_seconds: float | None = None,
    source_id: int | None = None,
) -> LyricsDocument:
    """Convert raw plain-text lyrics into a ``LyricsDocument``.

    Preserves line order without assigning any timestamps.
    """
    normalized = plain_text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        return LyricsDocument(
            sync_type=LyricsSyncType.NONE,
            title=title,
            artist=artist,
            album=album,
            duration_seconds=duration_seconds,
            source_id=source_id,
        )

    lines = tuple(
        LyricLine(text=line.strip(), start_ms=None, end_ms=None, words=())
        for line in normalized.split("\n")
    )
    return LyricsDocument(
        sync_type=LyricsSyncType.PLAIN,
        lines=lines,
        plain_text=normalized,
        title=title,
        artist=artist,
        album=album,
        duration_seconds=duration_seconds,
        source_id=source_id,
    )
