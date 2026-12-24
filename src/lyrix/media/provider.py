"""Abstract provider interface for media playback detection."""

from __future__ import annotations

from abc import ABC, abstractmethod

from lyrix.core.models import MediaSnapshot


class MediaProvider(ABC):
    """Contract implemented by all media detection backends.

    Keeping this interface provider-agnostic lets LYRIX add future backends
    alongside Windows GSMTC without changing UI or synchronization code.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable identifier for this provider."""

    @property
    @abstractmethod
    def is_available(self) -> bool:
        """Return True if the provider's runtime dependencies are available."""

    @abstractmethod
    async def initialize(self) -> bool:
        """Initialize provider resources.

        Returns:
            True if the provider is ready to poll snapshots, False otherwise.
        """

    @abstractmethod
    async def get_snapshot(self) -> MediaSnapshot:
        """Capture and return the latest media playback snapshot."""

    @abstractmethod
    async def close(self) -> None:
        """Release any resources held by the provider."""

    async def toggle_play_pause(self) -> bool:
        """Toggle playback on the active session when supported."""
        return False

    async def skip_next(self) -> bool:
        """Skip to the next track on the active session when supported."""
        return False

    async def skip_previous(self) -> bool:
        """Skip to the previous track on the active session when supported."""
        return False
