"""Parser for the YAML-based LRCLIB Lyricsfile format (word-level sync)."""

from __future__ import annotations

from typing import Any

import yaml

from lyrix.parsing.models import (
    LyricLine,
    LyricsDocument,
    LyricsParseError,
    LyricsSyncType,
    LyricWord,
)


def _to_non_negative_int(value: Any) -> int | None:
    """Convert numeric millisecond values safely; reject booleans and negatives."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        ival = int(value)
        return ival if ival >= 0 else None
    return None


def _parse_words(raw_words: Any) -> tuple[LyricWord, ...]:
    """Extract validated word-level timestamps from a Lyricsfile line entry."""
    if not isinstance(raw_words, list):
        return ()

    words: list[LyricWord] = []
    for item in raw_words:
        if not isinstance(item, dict):
            continue
        text = item.get("text")
        start_ms = _to_non_negative_int(item.get("start_ms"))
        if not isinstance(text, str) or start_ms is None:
            continue
        end_ms = _to_non_negative_int(item.get("end_ms"))
        if end_ms is not None and end_ms < start_ms:
            end_ms = None
        words.append(LyricWord(text=text, start_ms=start_ms, end_ms=end_ms))

    words.sort(key=lambda w: w.start_ms)
    return tuple(words)


def parse_lyricsfile(
    raw_yaml: str,
    fallback_title: str = "",
    fallback_artist: str = "",
    fallback_album: str = "",
    fallback_duration_seconds: float | None = None,
    source_id: int | None = None,
) -> LyricsDocument:
    """Parse an LRCLIB YAML Lyricsfile string into a ``LyricsDocument``.

    Classifies the document strictly according to the real timing data present:
    - ``INSTRUMENTAL`` when ``metadata.instrumental`` is True.
    - ``WORD_SYNCED`` only when at least one line includes valid word timings.
    - ``LINE_SYNCED`` when lines have ``start_ms`` but no word timings.
    - ``PLAIN`` when only plain text is present.
    - ``NONE`` when no usable content is present.

    Raises:
        LyricsParseError: If ``raw_yaml`` is invalid YAML or not a mapping.
    """
    try:
        data = yaml.safe_load(raw_yaml)
    except yaml.YAMLError as exc:
        raise LyricsParseError(f"Invalid Lyricsfile YAML: {exc}") from exc

    if not isinstance(data, dict):
        raise LyricsParseError("Lyricsfile root document must be a YAML mapping.")

    metadata = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
    title = str(metadata.get("title") or fallback_title).strip()
    artist = str(metadata.get("artist") or fallback_artist).strip()
    album = str(metadata.get("album") or fallback_album).strip()

    duration_ms = _to_non_negative_int(metadata.get("duration_ms"))
    duration_seconds = (
        duration_ms / 1000.0 if duration_ms is not None else fallback_duration_seconds
    )
    instrumental = bool(metadata.get("instrumental", False))

    if instrumental:
        return LyricsDocument(
            sync_type=LyricsSyncType.INSTRUMENTAL,
            title=title,
            artist=artist,
            album=album,
            duration_seconds=duration_seconds,
            instrumental=True,
            source_id=source_id,
            raw_lyricsfile=raw_yaml,
        )

    raw_lines = data.get("lines")
    parsed_lines: list[LyricLine] = []
    any_word_timing = False
    any_line_timing = False

    if isinstance(raw_lines, list):
        for entry in raw_lines:
            if not isinstance(entry, dict):
                continue
            text_val = entry.get("text")
            if not isinstance(text_val, str):
                continue
            start_ms = _to_non_negative_int(entry.get("start_ms"))
            end_ms = _to_non_negative_int(entry.get("end_ms"))
            if end_ms is not None and start_ms is not None and end_ms < start_ms:
                end_ms = None

            words = _parse_words(entry.get("words"))
            if words:
                any_word_timing = True
            if start_ms is not None:
                any_line_timing = True

            parsed_lines.append(
                LyricLine(
                    text=text_val,
                    start_ms=start_ms,
                    end_ms=end_ms,
                    words=words,
                )
            )

    parsed_lines.sort(
        key=lambda ln: (ln.start_ms is None, ln.start_ms if ln.start_ms is not None else 0)
    )

    plain_field = data.get("plain")
    plain_text = (
        plain_field.replace("\r\n", "\n").replace("\r", "\n").strip()
        if isinstance(plain_field, str)
        else ""
    )

    if any_word_timing:
        sync_type = LyricsSyncType.WORD_SYNCED
        if not plain_text:
            plain_text = "\n".join(line.text for line in parsed_lines if line.text)
    elif any_line_timing:
        sync_type = LyricsSyncType.LINE_SYNCED
        if not plain_text:
            plain_text = "\n".join(line.text for line in parsed_lines if line.text)
    elif parsed_lines:
        sync_type = LyricsSyncType.PLAIN
        if not plain_text:
            plain_text = "\n".join(line.text for line in parsed_lines if line.text)
    elif plain_text:
        sync_type = LyricsSyncType.PLAIN
        parsed_lines = [
            LyricLine(text=line.strip(), start_ms=None, end_ms=None, words=())
            for line in plain_text.split("\n")
        ]
    else:
        sync_type = LyricsSyncType.NONE

    return LyricsDocument(
        sync_type=sync_type,
        lines=tuple(parsed_lines),
        plain_text=plain_text,
        title=title,
        artist=artist,
        album=album,
        duration_seconds=duration_seconds,
        instrumental=False,
        source_id=source_id,
        raw_lyricsfile=raw_yaml,
    )
