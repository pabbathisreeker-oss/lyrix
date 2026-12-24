"""Unit tests for the asynchronous LRCLIB API client."""

from __future__ import annotations

import httpx
import pytest

from lyrix.lyrics.lrclib_client import (
    LrcLibClient,
    LrcLibHttpError,
    LrcLibRateLimitError,
    LrcLibTimeoutError,
    build_fallback_queries,
    parse_retry_after,
)


@pytest.mark.asyncio
async def test_client_get_and_search_fallback() -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if request.url.path == "/api/get":
            return httpx.Response(404)
        if request.url.path == "/api/search":
            return httpx.Response(
                200,
                json=[
                    {
                        "id": 1,
                        "trackName": "Midnight City",
                        "artistName": "M83",
                        "duration": 200,
                        "plainLyrics": "Waiting in a car",
                    },
                    {
                        "id": 2,
                        "trackName": "Midnight City",
                        "artistName": "M83",
                        "albumName": "Hurry Up",
                        "duration": 244,
                        "syncedLyrics": "[00:12.00]Waiting in a car",
                    },
                ],
            )
        return httpx.Response(500)

    client = LrcLibClient(transport=httpx.MockTransport(handler))
    try:
        result = await client.find_best_match(
            track_name="Midnight City",
            artist_name="M83",
            album_name="Hurry Up",
            duration_seconds=244,
        )
    finally:
        await client.aclose()

    assert calls == ["/api/get", "/api/search"]
    assert result is not None
    assert result["id"] == 2


@pytest.mark.asyncio
async def test_client_respects_retry_after_on_429() -> None:
    now = [100.0]

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"Retry-After": "30"})

    client = LrcLibClient(
        transport=httpx.MockTransport(handler),
        monotonic_clock=lambda: now[0],
    )
    try:
        with pytest.raises(LrcLibRateLimitError) as exc_info:
            await client.get_lyrics("Song", "Artist")
        assert exc_info.value.retry_after_seconds == pytest.approx(30.0)
        assert client.is_rate_limited is True

        # Second call during cooldown fails locally without hitting transport.
        now[0] = 110.0
        with pytest.raises(LrcLibRateLimitError) as second_exc:
            await client.get_lyrics("Song", "Artist")
        assert second_exc.value.retry_after_seconds == pytest.approx(20.0)
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_client_handles_timeout_and_http_errors() -> None:
    def timeout_handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    timeout_client = LrcLibClient(transport=httpx.MockTransport(timeout_handler))
    try:
        with pytest.raises(LrcLibTimeoutError):
            await timeout_client.get_lyrics("Song", "Artist")
    finally:
        await timeout_client.aclose()

    def error_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="Service unavailable")

    error_client = LrcLibClient(transport=httpx.MockTransport(error_handler))
    try:
        with pytest.raises(LrcLibHttpError) as exc_info:
            await error_client.get_lyrics("Song", "Artist")
        assert exc_info.value.status_code == 503
    finally:
        await error_client.aclose()


def test_parse_retry_after_handles_invalid_and_numeric_values() -> None:
    assert parse_retry_after("45") == pytest.approx(45.0)
    assert parse_retry_after("-5") == pytest.approx(0.0)
    assert parse_retry_after("not-a-date", default_seconds=12.0) == pytest.approx(12.0)
    assert parse_retry_after(None, default_seconds=15.0) == pytest.approx(15.0)


@pytest.mark.asyncio
async def test_client_skips_get_when_duration_exceeds_lrclib_limit() -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        return httpx.Response(200, json=[])

    client = LrcLibClient(transport=httpx.MockTransport(handler))
    try:
        result = await client.find_best_match(
            track_name="Long Lecture",
            artist_name="Channel",
            duration_seconds=3605,
        )
    finally:
        await client.aclose()

    assert result is None
    assert calls[0] == "/api/search"


def test_build_fallback_queries_extracts_artist_and_strips_video_noise() -> None:
    queries = build_fallback_queries(
        "Tame Impala - One More Hour (Official Audio) |🎧Use Headphones🎧",
        "tameimpalaVEVO",
    )
    assert ("One More Hour", "Tame Impala") in queries
    assert ("One More Hour", "") in queries


@pytest.mark.asyncio
async def test_client_falls_back_to_normalized_artist_and_title_for_youtube_titles() -> None:
    seen_queries: list[tuple[str, str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        t = request.url.params.get("track_name", "")
        a = request.url.params.get("artist_name", "")
        seen_queries.append((request.url.path, t, a))
        if t == "One More Hour" and a == "Tame Impala":
            return httpx.Response(
                200,
                json={
                    "id": 77,
                    "trackName": "One More Hour",
                    "artistName": "Tame Impala",
                    "duration": 433,
                    "syncedLyrics": "[00:10.00]Whatever I've done",
                },
            )
        if request.url.path == "/api/get":
            return httpx.Response(404)
        return httpx.Response(200, json=[])

    client = LrcLibClient(transport=httpx.MockTransport(handler))
    try:
        result = await client.find_best_match(
            track_name="Tame Impala - One More Hour (Official Audio)",
            artist_name="tameimpalaVEVO",
            duration_seconds=433,
        )
    finally:
        await client.aclose()

    assert result is not None
    assert result["id"] == 77
    assert ("/api/get", "One More Hour", "Tame Impala") in seen_queries
