"""Metadata registry for LYRIX Immersive lyric formations."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class FormationId(Enum):
    """Identifiers for the eight spatial lyric formations."""

    CONSTELLATION = "constellation"
    ORBIT = "orbit"
    GALAXY_SPIRAL = "galaxy_spiral"
    WAVEFORM = "waveform"
    AURORA = "aurora"
    BLOOM = "bloom"
    ECHO_TRAIL = "echo_trail"
    METEOR = "meteor"


@dataclass(frozen=True, slots=True)
class FormationMetadata:
    """Display and QML source metadata for a lyric formation."""

    formation_id: FormationId
    name: str
    description: str
    qml_filename: str


FORMATIONS: tuple[FormationMetadata, ...] = (
    FormationMetadata(
        formation_id=FormationId.CONSTELLATION,
        name="Star Constellation",
        description="Dispersed words linked by hairline star trails and sparkle nodes.",
        qml_filename="ConstellationFormation.qml",
    ),
    FormationMetadata(
        formation_id=FormationId.ORBIT,
        name="Orbit",
        description="Words revolve along an elliptical orbital ring around a central star.",
        qml_filename="OrbitFormation.qml",
    ),
    FormationMetadata(
        formation_id=FormationId.GALAXY_SPIRAL,
        name="Galaxy Spiral",
        description="Words unfurl outward along a luminous golden-angle spiral.",
        qml_filename="GalaxySpiralFormation.qml",
    ),
    FormationMetadata(
        formation_id=FormationId.WAVEFORM,
        name="Waveform",
        description="Words ride a smooth musical soundwave curve across the screen.",
        qml_filename="WaveformFormation.qml",
    ),
    FormationMetadata(
        formation_id=FormationId.AURORA,
        name="Aurora",
        description="Words float across curved northern-lights ribbons and soft gradients.",
        qml_filename="AuroraFormation.qml",
    ),
    FormationMetadata(
        formation_id=FormationId.BLOOM,
        name="Bloom",
        description="Words open radially like glowing petals from a central point.",
        qml_filename="BloomFormation.qml",
    ),
    FormationMetadata(
        formation_id=FormationId.ECHO_TRAIL,
        name="Echo Trail",
        description="Active word stays prominent while earlier words leave fading echoes.",
        qml_filename="EchoTrailFormation.qml",
    ),
    FormationMetadata(
        formation_id=FormationId.METEOR,
        name="Meteor",
        description="Words streak along diagonal paths with luminous meteor trails.",
        qml_filename="MeteorFormation.qml",
    ),
)

_FORMATION_MAP: dict[FormationId, FormationMetadata] = {
    meta.formation_id: meta for meta in FORMATIONS
}


def list_formation_metadata() -> tuple[FormationMetadata, ...]:
    """Return ordered metadata for all registered lyric formations."""
    return FORMATIONS


def get_formation_metadata(formation_id: FormationId) -> FormationMetadata:
    """Return metadata for ``formation_id``."""
    return _FORMATION_MAP[formation_id]
