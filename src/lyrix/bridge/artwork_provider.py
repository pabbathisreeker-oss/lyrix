"""QQuickImageProvider serving cached album artwork directly from memory."""

from __future__ import annotations

from PySide6.QtCore import QSize
from PySide6.QtGui import QImage
from PySide6.QtQuick import QQuickImageProvider

from lyrix.artwork.processor import ArtworkProcessor


class ArtworkImageProvider(QQuickImageProvider):
    """Serves ``image://artwork/full/<hash>`` and ``image://artwork/bg/<hash>``."""

    def __init__(self, processor: ArtworkProcessor) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image)
        self._processor = processor

    def requestImage(
        self,
        image_id: str,
        size: QSize,
        requested_size: QSize,
    ) -> QImage:
        """Return the cached full or downscaled background artwork ``QImage``."""
        _ = (size, requested_size)
        parts = image_id.split("/", 1)
        if len(parts) != 2:
            return QImage()

        variant, artwork_hash = parts[0], parts[1].split("?", 1)[0]
        cached = self._processor.get_cached(artwork_hash)
        if cached is None:
            return QImage()

        raw_bytes = (
            cached.full_image_bytes
            if variant == "full"
            else cached.background_image_bytes
        )
        image = QImage()
        image.loadFromData(raw_bytes)
        if not image.isNull() and size is not None:
            size.setWidth(image.width())
            size.setHeight(image.height())
        return image
