"""
Conversion registry — central catalog of all supported conversions.

Every converter module (ffmpeg, pandoc, images, etc.) calls ``register()``
at import time to add its conversions to the global registry.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Tuple

# Type alias for converter functions: (input_path, output_path, options) -> None
ConverterFn = Callable[[str, str, dict], None]


@dataclass(frozen=True)
class Conversion:
    """Describes a single file conversion capability.

    Attributes:
        key:        Unique identifier, e.g. ``"audio_to_mp3"``.
        label:      Human-readable name shown in the UI.
        input_exts: Tuple of file extensions this conversion accepts.
        output_ext: The extension of the output file.
        engine:     The underlying tool (``"ffmpeg"``, ``"pandoc"``, ``"pillow"``).
        category:   Grouping for the UI (``"audio"``, ``"video"``, ``"document"``, ``"image"``).
        run:        Callable that performs the actual conversion.
    """

    key: str
    label: str
    input_exts: Tuple[str, ...]
    output_ext: str
    engine: str
    category: str
    run: ConverterFn


# -- Internal registry -----------------------------------------------------

_registry: Dict[str, Conversion] = {}


def register(conversion: Conversion) -> None:
    """Add a ``Conversion`` to the global registry."""
    _registry[conversion.key] = conversion


def all_conversions() -> List[Conversion]:
    """Return every registered conversion, sorted alphabetically by label."""
    return sorted(_registry.values(), key=lambda c: c.label.lower())


def get_conversion(key: str) -> Conversion:
    """Look up a single conversion by its key.

    Raises:
        KeyError: If *key* is not in the registry.
    """
    return _registry[key]


def outputs_for_input_ext(ext: str) -> List[Conversion]:
    """Return all conversions that accept the given input extension."""
    ext = ext.lower().lstrip(".")
    return [c for c in all_conversions() if ext in c.input_exts]
