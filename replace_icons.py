#!/usr/bin/env fontforge
"""Build a configured font by replacing selected Nerd Font glyphs with SVGs.

Run with FontForge's Python interpreter:
    fontforge -script replace_icons.py CONFIG
"""

from __future__ import print_function

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

try:
    import fontforge
    import psMat
except ImportError:
    sys.stderr.write(
        "This script must run under FontForge: fontforge -script replace_icons.py\n"
    )
    raise SystemExit(2)


SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CSS_COLOR_RE = re.compile(r"var\(--[^)]+\)")


def absolute_from(base, value):
    return value if os.path.isabs(value) else os.path.join(base, value)


def monochrome_svg(source, destination):
    """Resolve editor-theme CSS colors without changing SVG geometry."""
    with open(source, "r") as handle:
        svg = handle.read()
    svg = CSS_COLOR_RE.sub("#000000", svg)
    with open(destination, "w") as handle:
        handle.write(svg)


def trace_svg(source, destination, temp_dir, stem, resolution):
    """Convert visible SVG strokes/effects to closed monochrome contours."""
    clean_svg = os.path.join(temp_dir, stem + "-clean.svg")
    png = os.path.join(temp_dir, stem + ".png")
    pbm = os.path.join(temp_dir, stem + ".pbm")
    monochrome_svg(source, clean_svg)
    subprocess.run(
        ["rsvg-convert", "-w", str(resolution), "-h", str(resolution),
         "-o", png, clean_svg], check=True
    )
    subprocess.run(
        ["magick", png, "-background", "white", "-alpha", "background",
         "-colorspace", "Gray", "-threshold", "90%", pbm], check=True
    )
    subprocess.run(
        ["potrace", "--svg", "--tight", "--output", destination, pbm],
        check=True,
    )


def load_mapping(path):
    with open(path, "r") as handle:
        data = json.load(handle)
    entries = data.get("replacements")
    if not isinstance(entries, list) or not entries:
        raise ValueError("mapping must contain a non-empty 'replacements' array")
    seen = {}
    unique_entries = []
    for entry in entries:
        cp = int(entry["codepoint"].replace("U+", ""), 16)
        if cp in seen:
            if seen[cp]["svg"] != entry["svg"]:
                raise ValueError(
                    "conflicting SVGs for U+%04X: %s and %s"
                    % (cp, seen[cp]["svg"], entry["svg"])
                )
            continue
        seen[cp] = entry
        entry["_codepoint"] = cp
        unique_entries.append(entry)
    return data, unique_entries


def fit_glyph(glyph, advance, ascent, descent, margin_ratio):
    """Uniformly fit and center an imported outline in one font cell."""
    x_min, y_min, x_max, y_max = glyph.boundingBox()
    width, height = x_max - x_min, y_max - y_min
    if width <= 0 or height <= 0:
        raise ValueError("SVG produced an empty outline")

    margin = advance * margin_ratio
    available_width = advance - 2 * margin
    vertical_margin = (ascent + descent) * margin_ratio
    available_height = ascent + descent - 2 * vertical_margin
    scale = min(available_width / width, available_height / height)
    glyph.transform(psMat.translate(-x_min, -y_min))
    glyph.transform(psMat.scale(scale))

    scaled_width, scaled_height = width * scale, height * scale
    left = (advance - scaled_width) / 2.0
    bottom = -descent + vertical_margin + (available_height - scaled_height) / 2.0
    glyph.transform(psMat.translate(round(left), round(bottom)))
    # Do not run removeOverlap/correctDirection here. Many source icons are
    # deliberately open, stroked paths; boolean cleanup corrupts their shape.
    # FontForge expands strokes and converts curves when generating the TTF.
    glyph.width = int(advance)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "config",
        help="path to the JSON icon-replacement config file",
    )
    parser.add_argument("--source", default="SymbolsNerdFont-Regular.ttf")
    parser.add_argument(
        "--output",
        default=None,
        help="output font path (default: the mapping's 'output_font' field)",
    )
    parser.add_argument(
        "--advance-width", type=int, default=None,
        help="fixed advance for replaced glyphs (default: font em size)",
    )
    parser.add_argument(
        "--margin", type=float, default=0.08,
        help=(
            "fractional padding on each side of the glyph cell "
            "(default: 0.08, giving icons an 84%% target box)"
        ),
    )
    parser.add_argument(
        "--trace-resolution", type=int, default=1024,
        help="SVG rasterization size before vector tracing (default: 1024)",
    )
    args = parser.parse_args()
    if not 0 <= args.margin < 0.5:
        parser.error("--margin must be at least 0 and less than 0.5")
    if args.trace_resolution < 256:
        parser.error("--trace-resolution must be at least 256")
    missing_tools = [name for name in ("rsvg-convert", "magick", "potrace")
                     if shutil.which(name) is None]
    if missing_tools:
        parser.error("missing SVG conversion tool(s): " + ", ".join(missing_tools))

    source = absolute_from(SCRIPT_DIR, args.source)
    mapping_path = absolute_from(SCRIPT_DIR, args.config)
    mapping, entries = load_mapping(mapping_path)
    output_name = args.output or mapping.get("output_font")
    if not isinstance(output_name, str) or not output_name.strip():
        parser.error(
            "mapping must contain a non-empty 'output_font' field "
            "unless --output is provided"
        )
    output = absolute_from(SCRIPT_DIR, output_name)
    icon_dir = absolute_from(SCRIPT_DIR, mapping.get("icon_directory", "css-variables"))

    missing = [e["svg"] for e in entries if not os.path.isfile(os.path.join(icon_dir, e["svg"]))]
    if missing:
        raise FileNotFoundError("missing SVG file(s): " + ", ".join(sorted(missing)))
    if not os.path.isfile(source):
        raise FileNotFoundError(source)

    font = fontforge.open(source)
    advance = args.advance_width or font.em
    if advance <= 0:
        raise ValueError("advance width must be positive")

    with tempfile.TemporaryDirectory(prefix="bettericons-") as temp_dir:
        for entry in entries:
            cp = entry["_codepoint"]
            source_svg = os.path.join(icon_dir, entry["svg"])
            clean_svg = os.path.join(temp_dir, "%05X-traced.svg" % cp)
            trace_svg(source_svg, clean_svg, temp_dir, "%05X" % cp,
                      args.trace_resolution)
            glyph = font.createChar(cp)
            glyph.clear()
            glyph.importOutlines(clean_svg, scale=False)
            fit_glyph(glyph, advance, font.ascent, font.descent, args.margin)
            # Deterministic production name; the Unicode cmap remains authoritative.
            glyph.glyphname = "uni%05X" % cp
            print("U+%05X <- %s" % (cp, entry["svg"]))

    font.familyname = "BetterIcons"
    font.fullname = "BetterIcons Regular"
    font.fontname = "BetterIcons-Regular"
    font.weight = "Regular"
    font.appendSFNTName("English (US)", "Preferred Family", "BetterIcons")
    font.appendSFNTName("English (US)", "Preferred Styles", "Regular")
    font.comment = "Nerd Fonts Symbols with selected glyphs replaced from SVG assets."
    font.generate(output)
    font.close()
    print("Generated %s (%d replacements, advance width %d)" % (output, len(entries), advance))


if __name__ == "__main__":
    main()
