"""Unit tests for shared media domain models and formatting helpers."""

from __future__ import annotations

from lyrix.core.models import MediaTrack, format_duration, humanize_app_id


def test_format_duration_handles_standard_and_missing_values() -> None:
    assert format_duration(None) == "--:--"
    assert format_duration(-5.0) == "--:--"
    assert format_duration(0.0) == "0:00"
    assert format_duration(65.9) == "1:05"
    assert format_duration(3661.0) == "1:01:01"


def test_humanize_app_id_maps_known_windows_players() -> None:
    assert humanize_app_id("Spotify.exe") == "Spotify"
    assert humanize_app_id("OperaSoftware.OperaWebBrowser.1746705471") == "Opera"
    assert humanize_app_id("Microsoft.ZuneMusic_8wekyb3d8bbwe!Microsoft.ZuneMusic") == (
        "Windows Media Player"
    )
    assert humanize_app_id("MyPlayer.exe") == "MyPlayer"
    assert humanize_app_id("") == "Unknown App"


def test_media_track_identity_key_is_case_and_whitespace_insensitive() -> None:
    first = MediaTrack(title="Hello", artist="Adele", album="25", source_app_id="Spotify")
    second = MediaTrack(
        title="  hello ", artist="adele", album="25", source_app_id="spotify"
    )
    assert first.identity_key == second.identity_key
    assert first.has_metadata is True
    assert MediaTrack().has_metadata is False
