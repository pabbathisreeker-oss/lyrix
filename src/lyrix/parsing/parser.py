"""Unified entry point for parsing LRCLIB API records."""

from __future__ import annotations

from typing import Any

from lyrix.core.logging_config import get_logger
from lyrix.parsing.lrc_parser import parse_lrc_lyrics
from lyrix.parsing.lyricsfile_parser import parse_lyricsfile
from lyrix.parsing.models import LyricsDocument, LyricsParseError, LyricsSyncType
from lyrix.parsing.plain_parser import parse_plain_lyrics

logger = get_logger(__name__)


def parse_lrclib_record(
    record: dict[str, Any],
    from_cache: bool = False,
) -> LyricsDocument:
    """Parse an LRCLIB JSON track record into the most accurate ``LyricsDocument``.

    Selects the richest genuine timing format available without ever inventing
    timestamps:
    1. Valid Lyricsfile with word-level timings (``WORD_SYNCED``) or instrumental.
    2. Standard ``syncedLyrics`` LRC (``LINE_SYNCED``).
    3. Valid Lyricsfile with line-level or plain lyrics.
    4. ``plainLyrics`` (``PLAIN``).
    """
    source_id = record.get("id") if isinstance(record.get("id"), int) else None
    title = str(record.get("trackName") or record.get("name") or "").strip()
    artist = str(record.get("artistName") or "").strip()
    album = str(record.get("albumName") or "").strip()
    raw_duration = record.get("duration")
    duration_seconds = (
        float(raw_duration)
        if isinstance(raw_duration, (int, float)) and not isinstance(raw_duration, bool)
        else None
    )
    is_instrumental = bool(record.get("instrumental", False))

    raw_lyricsfile = record.get("lyricsfile")
    raw_synced = record.get("syncedLyrics")
    raw_plain = record.get("plainLyrics")

    lyricsfile_doc: LyricsDocument | None = None
    if isinstance(raw_lyricsfile, str) and raw_lyricsfile.strip():
        try:
            lyricsfile_doc = parse_lyricsfile(
                raw_lyricsfile,
                fallback_title=title,
                fallback_artist=artist,
                fallback_album=album,
                fallback_duration_seconds=duration_seconds,
                source_id=source_id,
            )
        except LyricsParseError as exc:
            logger.warning("Failed to parse LRCLIB lyricsfile (id=%s): %s", source_id, exc)

    if lyricsfile_doc is not None and lyricsfile_doc.sync_type in (
        LyricsSyncType.WORD_SYNCED,
        LyricsSyncType.INSTRUMENTAL,
    ):
        return _attach_metadata(
            lyricsfile_doc,
            raw_synced=raw_synced if isinstance(raw_synced, str) else None,
            raw_lyricsfile=raw_lyricsfile,
            from_cache=from_cache,
        )

    if is_instrumental:
        return LyricsDocument(
            sync_type=LyricsSyncType.INSTRUMENTAL,
            title=title,
            artist=artist,
            album=album,
            duration_seconds=duration_seconds,
            instrumental=True,
            source_id=source_id,
            raw_synced_lrc=raw_synced if isinstance(raw_synced, str) else None,
            raw_lyricsfile=raw_lyricsfile if isinstance(raw_lyricsfile, str) else None,
            from_cache=from_cache,
        )

    if isinstance(raw_synced, str) and raw_synced.strip():
        lrc_doc = parse_lrc_lyrics(
            raw_synced,
            title=title,
            artist=artist,
            album=album,
            duration_seconds=duration_seconds,
            source_id=source_id,
        )
        if lrc_doc.sync_type == LyricsSyncType.LINE_SYNCED:
            return _attach_metadata(
                lrc_doc,
                raw_synced=raw_synced,
                raw_lyricsfile=raw_lyricsfile if isinstance(raw_lyricsfile, str) else None,
                from_cache=from_cache,
            )

    if lyricsfile_doc is not None and lyricsfile_doc.sync_type != LyricsSyncType.NONE:
        return _attach_metadata(
            lyricsfile_doc,
            raw_synced=raw_synced if isinstance(raw_synced, str) else None,
            raw_lyricsfile=raw_lyricsfile,
            from_cache=from_cache,
        )

    if isinstance(raw_plain, str) and raw_plain.strip():
        plain_doc = parse_plain_lyrics(
            raw_plain,
            title=title,
            artist=artist,
            album=album,
            duration_seconds=duration_seconds,
            source_id=source_id,
        )
        return _attach_metadata(
            plain_doc,
            raw_synced=None,
            raw_lyricsfile=raw_lyricsfile if isinstance(raw_lyricsfile, str) else None,
            from_cache=from_cache,
        )

    return LyricsDocument(
        sync_type=LyricsSyncType.NONE,
        title=title,
        artist=artist,
        album=album,
        duration_seconds=duration_seconds,
        source_id=source_id,
        from_cache=from_cache,
    )


def _attach_metadata(
    doc: LyricsDocument,
    raw_synced: str | None,
    raw_lyricsfile: str | None,
    from_cache: bool,
) -> LyricsDocument:
    """Return a copy of ``doc`` carrying raw payload references and cache flag."""
    return LyricsDocument(
        sync_type=doc.sync_type,
        lines=doc.lines,
        plain_text=doc.plain_text,
        title=doc.title,
        artist=doc.artist,
        album=doc.album,
        duration_seconds=doc.duration_seconds,
        instrumental=doc.instrumental,
        source=doc.source,
        source_id=doc.source_id,
        raw_synced_lrc=raw_synced if raw_synced is not None else doc.raw_synced_lrc,
        raw_lyricsfile=raw_lyricsfile if raw_lyricsfile is not None else doc.raw_lyricsfile,
        from_cache=from_cache,
    )
