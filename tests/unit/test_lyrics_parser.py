"""Unit tests with fixtures for plain, LRC, and Lyricsfile parsers."""

from __future__ import annotations

import pytest

from lyrix.parsing.lrc_parser import parse_lrc_lyrics
from lyrix.parsing.lyricsfile_parser import parse_lyricsfile
from lyrix.parsing.models import LyricsParseError, LyricsSyncType
from lyrix.parsing.parser import parse_lrclib_record
from lyrix.parsing.plain_parser import parse_plain_lyrics

PLAIN_FIXTURE = """
Line one of the song
Line two of the song
Chorus line
""".strip()

LRC_FIXTURE = """
[ar:Example Artist]
[ti:Example Song]
[al:Example Album]
[offset:500]
[00:12.50]First synced line
[00:16.250][01:02.00]Repeated chorus line
[00:20]Third line without fraction
""".strip()

LYRICSFILE_WORD_SYNC_FIXTURE = """
version: "1.0"
metadata:
  title: "Word Sync Song"
  artist: "Timing Artist"
  album: "Precision"
  duration_ms: 195000
  instrumental: false
lines:
  - text: "Hello bright world"
    start_ms: 1000
    end_ms: 3000
    words:
      - text: "Hello "
        start_ms: 1000
        end_ms: 1500
      - text: "bright "
        start_ms: 1500
        end_ms: 2200
      - text: "world"
        start_ms: 2200
        end_ms: 3000
  - text: "Second line"
    start_ms: 4000
    end_ms: 5500
    words:
      - text: "Second "
        start_ms: 4000
        end_ms: 4700
      - text: "line"
        start_ms: 4700
        end_ms: 5500
""".strip()

LYRICSFILE_LINE_ONLY_FIXTURE = """
version: "1.0"
metadata:
  title: "Line Only YAML"
  artist: "Artist"
lines:
  - text: "Only line start timestamp"
    start_ms: 5000
""".strip()

LYRICSFILE_INSTRUMENTAL_FIXTURE = """
version: "1.0"
metadata:
  title: "Quiet Interlude"
  artist: "Composer"
  instrumental: true
""".strip()


def test_parse_plain_lyrics_has_no_timestamps() -> None:
    doc = parse_plain_lyrics(PLAIN_FIXTURE, title="Demo", artist="Artist")
    assert doc.sync_type == LyricsSyncType.PLAIN
    assert len(doc.lines) == 3
    assert all(line.start_ms is None for line in doc.lines)
    assert all(not line.has_word_timing for line in doc.lines)
    assert doc.word_count_timed == 0


def test_parse_lrc_lyrics_never_invents_word_timing() -> None:
    doc = parse_lrc_lyrics(LRC_FIXTURE)
    assert doc.sync_type == LyricsSyncType.LINE_SYNCED
    assert doc.title == "Example Song"
    assert doc.artist == "Example Artist"
    assert doc.album == "Example Album"
    assert len(doc.lines) == 4  # Multi-timestamp line expands into 2 entries
    assert doc.lines[0].start_ms == 12000  # 12500 - 500ms offset
    assert doc.lines[1].start_ms == 15750  # 16250 - 500ms offset
    assert doc.lines[2].start_ms == 19500  # 20000 - 500ms offset
    assert doc.lines[3].start_ms == 61500  # 62000 - 500ms offset
    assert all(not line.has_word_timing for line in doc.lines)
    assert doc.word_count_timed == 0


def test_parse_lyricsfile_word_sync() -> None:
    doc = parse_lyricsfile(LYRICSFILE_WORD_SYNC_FIXTURE)
    assert doc.sync_type == LyricsSyncType.WORD_SYNCED
    assert doc.title == "Word Sync Song"
    assert doc.duration_seconds == pytest.approx(195.0)
    assert len(doc.lines) == 2
    assert doc.lines[0].has_word_timing is True
    assert doc.word_count_timed == 5
    assert doc.lines[0].words[1].text == "bright "
    assert doc.lines[0].words[1].start_ms == 1500
    assert doc.lines[0].words[1].end_ms == 2200


def test_parse_lyricsfile_line_only_not_marked_word_synced() -> None:
    doc = parse_lyricsfile(LYRICSFILE_LINE_ONLY_FIXTURE)
    assert doc.sync_type == LyricsSyncType.LINE_SYNCED
    assert doc.word_count_timed == 0
    assert doc.lines[0].start_ms == 5000


def test_parse_lyricsfile_instrumental_and_invalid() -> None:
    doc = parse_lyricsfile(LYRICSFILE_INSTRUMENTAL_FIXTURE)
    assert doc.sync_type == LyricsSyncType.INSTRUMENTAL
    assert doc.instrumental is True

    with pytest.raises(LyricsParseError):
        parse_lyricsfile("not: [valid: yaml")

    with pytest.raises(LyricsParseError):
        parse_lyricsfile("- just a list")


def test_parse_lrclib_record_selects_richest_honest_format() -> None:
    record = {
        "id": 42,
        "trackName": "Word Sync Song",
        "artistName": "Timing Artist",
        "albumName": "Precision",
        "duration": 195,
        "hasWordSync": True,
        "lyricsfile": LYRICSFILE_WORD_SYNC_FIXTURE,
        "syncedLyrics": LRC_FIXTURE,
        "plainLyrics": PLAIN_FIXTURE,
    }
    doc = parse_lrclib_record(record)
    assert doc.sync_type == LyricsSyncType.WORD_SYNCED
    assert doc.source_id == 42

    # Corrupt lyricsfile gracefully falls back to valid line-synced LRC.
    fallback_record = {
        "id": 99,
        "trackName": "Example Song",
        "artistName": "Example Artist",
        "lyricsfile": ": : broken yaml {{{",
        "syncedLyrics": LRC_FIXTURE,
        "plainLyrics": PLAIN_FIXTURE,
    }
    fallback_doc = parse_lrclib_record(fallback_record)
    assert fallback_doc.sync_type == LyricsSyncType.LINE_SYNCED
    assert fallback_doc.word_count_timed == 0
