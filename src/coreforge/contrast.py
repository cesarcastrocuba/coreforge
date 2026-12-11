"""WCAG 2.2 colour contrast, for design tokens and anything else that pairs two colours.

HandbookForge and DocForge each computed the same ratio to check their tokens; DesignForge
and MediaForge (caption colours) need it too. Colours are ``#RRGGBB`` or ``#RGB``.

Problem: ``contrast-low`` (error) when a pair is below its minimum.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from .result import Result

TEXT_MINIMUM = 4.5
"""WCAG 2.2 AA, normal text (1.4.3)."""
LARGE_TEXT_MINIMUM = 3.0
"""WCAG 2.2 AA, large text (1.4.3), and user-interface components and graphics (1.4.11)."""

_HEX = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})")


def parse_hex(value: str) -> tuple[int, int, int]:
    """``#RRGGBB`` or ``#RGB`` as three 0-255 channels."""

    if not _HEX.fullmatch(value):
        raise ValueError(f"not a #RRGGBB or #RGB colour: {value!r}")
    digits = value[1:]
    if len(digits) == 3:
        digits = "".join(c * 2 for c in digits)
    return int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16)


def relative_luminance(value: str) -> float:
    """WCAG relative luminance of an sRGB colour, 0 (black) to 1 (white)."""

    linear = []
    for channel in parse_hex(value):
        c = channel / 255
        linear.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast_ratio(foreground: str, background: str) -> float:
    """WCAG contrast ratio, 1 to 21; the order of the two colours does not matter."""

    bright, dark = sorted((relative_luminance(foreground), relative_luminance(background)), reverse=True)
    return (bright + 0.05) / (dark + 0.05)


@dataclass(frozen=True)
class Pair:
    """A foreground on a background that must reach ``minimum``; ``name`` says where it is used."""

    name: str
    foreground: str
    background: str
    minimum: float = TEXT_MINIMUM


def check_contrast(pairs: Iterable[Pair], *, product: str = "coreforge", file: str | None = None) -> Result:
    """One ``contrast-low`` error per pair below its minimum; ``data["ratios"]`` has every ratio."""

    result = Result(command="contrast", product=product)
    ratios: dict[str, float] = {}
    for pair in pairs:
        ratio = contrast_ratio(pair.foreground, pair.background)
        ratios[pair.name] = round(ratio, 2)
        if ratio < pair.minimum:
            result.add(
                "contrast-low",
                f"{pair.name}: {pair.foreground} on {pair.background} is {ratio:.2f}:1, below {pair.minimum:g}:1",
                file=file,
                ids=(pair.name,),
            )
    result.data["ratios"] = ratios
    return result
