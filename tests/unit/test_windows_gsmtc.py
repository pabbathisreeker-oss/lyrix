"""Unit tests for WindowsGsmtcProvider using injectable fake WinRT sessions."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum

import pytest

from lyrix.core.models import PlaybackStatus, ProviderState
from lyrix.media.windows_gsmtc import WindowsGsmtcProvider


class _FakeWinRtStatus(Enum):
    CLOSED = 0
    OPENED = 1
    CHANGING = 2
    STOPPED = 3
    PLAYING = 4
    PAUSED = 5


@dataclass
class _FakePlaybackInfo:
    playback_status: _FakeWinRtStatus


@dataclass
class _FakeMediaProps:
    title: str | None
    artist: str | None
    album_title: str | None


@dataclass
class _FakeTimeline:
    start_time: timedelta
    end_time: timedelta
    position: timedelta
    last_updated_time: datetime


class _FakeSession:
    def __init__(
        self,
        app_id: str,
        status: _FakeWinRtStatus,
        props: _FakeMediaProps | None,
        timeline: _FakeTimeline | None,
        raise_on_props: bool = False,
    ) -> None:
        self.source_app_user_model_id = app_id
        self._status = status
        self._props = props
        self._timeline = timeline
        self._raise_on_props = raise_on_props

    def get_playback_info(self) -> _FakePlaybackInfo:
        return _FakePlaybackInfo(playback_status=self._status)

    async def try_get_media_properties_async(self) -> _FakeMediaProps | None:
        if self._raise_on_props:
            raise RuntimeError("metadata unavailable")
        return self._props

    def get_timeline_properties(self) -> _FakeTimeline | None:
        return self._timeline


class _FakeManager:
    def __init__(
        self,
        sessions: list[_FakeSession],
        current: _FakeSession | None,
    ) -> None:
        self._sessions = sessions
        self._current = current

    def get_sessions(self) -> list[_FakeSession]:
        return self._sessions

    def get_current_session(self) -> _FakeSession | None:
        return self._current


@pytest.mark.asyncio
async def test_provider_extracts_active_session_and_extrapolates_position() -> None:
    updated_at = datetime(2026, 12, 19, 8, 0, 0, tzinfo=timezone.utc)
    now = updated_at + timedelta(seconds=5)

    active = _FakeSession(
        app_id="Spotify.exe",
        status=_FakeWinRtStatus.PLAYING,
        props=_FakeMediaProps("Night Drive", "Synthwave", "After Hours"),
        timeline=_FakeTimeline(
            start_time=timedelta(seconds=0),
            end_time=timedelta(seconds=200),
            position=timedelta(seconds=30),
            last_updated_time=updated_at,
        ),
    )
    manager = _FakeManager(sessions=[active], current=active)

    provider = WindowsGsmtcProvider(
        manager_factory=lambda: _async_return(manager),
        clock=lambda: now,
    )
    assert await provider.initialize() is True

    snapshot = await provider.get_snapshot()
    assert snapshot.provider_state == ProviderState.CONNECTED
    assert snapshot.active_app_name == "Spotify"
    assert snapshot.playback_status == PlaybackStatus.PLAYING
    assert snapshot.track is not None
    assert snapshot.track.title == "Night Drive"
    assert snapshot.track.artist == "Synthwave"
    assert snapshot.track.album == "After Hours"
    assert snapshot.position_seconds == pytest.approx(35.0)
    assert snapshot.duration_seconds == pytest.approx(200.0)
    assert len(snapshot.available_sessions) == 1
    assert snapshot.available_sessions[0].is_active is True


@pytest.mark.asyncio
async def test_provider_prefers_playing_session_when_current_is_none() -> None:
    paused = _FakeSession(
        app_id="vlc.exe",
        status=_FakeWinRtStatus.PAUSED,
        props=_FakeMediaProps("Paused Track", "Artist A", ""),
        timeline=None,
    )
    playing = _FakeSession(
        app_id="msedge.exe",
        status=_FakeWinRtStatus.PLAYING,
        props=_FakeMediaProps("Live Stream", "Artist B", None),
        timeline=None,
    )
    manager = _FakeManager(sessions=[paused, playing], current=None)

    provider = WindowsGsmtcProvider(manager_factory=lambda: _async_return(manager))
    await provider.initialize()

    snapshot = await provider.get_snapshot()
    assert snapshot.active_app_name == "Microsoft Edge"
    assert snapshot.playback_status == PlaybackStatus.PLAYING
    assert snapshot.track is not None
    assert snapshot.track.title == "Live Stream"
    assert snapshot.track.album == ""
    assert len(snapshot.available_sessions) == 2


@pytest.mark.asyncio
async def test_provider_handles_missing_metadata_and_exceptions() -> None:
    broken_session = _FakeSession(
        app_id="OperaSoftware.OperaWebBrowser.123",
        status=_FakeWinRtStatus.STOPPED,
        props=None,
        timeline=None,
        raise_on_props=True,
    )
    manager = _FakeManager(sessions=[broken_session], current=broken_session)

    provider = WindowsGsmtcProvider(manager_factory=lambda: _async_return(manager))
    await provider.initialize()

    snapshot = await provider.get_snapshot()
    assert snapshot.provider_state == ProviderState.CONNECTED
    assert snapshot.playback_status == PlaybackStatus.STOPPED
    assert snapshot.track is not None
    assert snapshot.track.title == ""
    assert snapshot.track.artist == ""
    assert snapshot.position_seconds is None
    assert snapshot.duration_seconds is None


@pytest.mark.asyncio
async def test_provider_handles_unavailable_initialization() -> None:
    async def _fail() -> None:
        raise RuntimeError("WinRT unavailable")

    provider = WindowsGsmtcProvider(manager_factory=_fail)
    assert await provider.initialize() is False
    assert provider.is_available is False

    snapshot = await provider.get_snapshot()
    assert snapshot.provider_state == ProviderState.UNAVAILABLE
    assert "WinRT unavailable" in snapshot.connection_message


async def _async_return(value: object) -> object:
    return value
