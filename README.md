# Nerd Patch

Nerd Patch brings VS Code icon themes to the terminal and Neovim. It patches the
glyphs in the Nerd Fonts Symbols font with SVG icons from a VS Code icon theme,
so applications that already use Nerd Font codepoints can render that theme's
icons as a fallback font.

![NeoVim with Catppuccin Icons](./nerd-patch.png)

## Downloads

Prebuilt fonts for the Catppuccin and default VS Code icon themes are available
from the project's [Releases](../../releases) page.

## Install a font

1. Download and install the `.ttf` file for the icon theme you want.
2. Restart the terminal, Neovim frontend, or other application after installing
   the font.
3. Configure `BetterIcons` as a fallback after your normal coding font.

> Install **only one** Nerd Patch font at a time. Every release uses the same
> font family name (`BetterIcons`), so installing more than one makes the font
> selected by your system unpredictable.

### Neovide

Add `BetterIcons` as a fallback font in your Neovide configuration:

```toml
# --- Fonts ---
[font]
size = 14

[[font.normal]]
family = "Dank Mono"

# fallback font
[[font.normal]]
family = "BetterIcons" # Set as fallback font
```

### Ghostty

Set your regular font first, followed by `BetterIcons`:

```ini
# --- Fonts ---
font-family = "Dank Mono"
font-family = "BetterIcons" # Set as fallback font
font-family = "Vazir Code Hack"
```

> Other terminals should have the same general configuration.

## Create an icon-theme configuration

A configuration maps Nerd Font codepoints to SVG files from an icon theme. See
[catppuccin](catppuccin/) for a complete SVG asset directory and
[`catpuccin.json`](catpuccin.json) for an example mapping.

Create a JSON file with the following fields:

```json
{
  "schema_version": 1,
  "source_font": "SymbolsNerdFont-Regular.ttf",
  "output_font": "BetterIcons-My-Theme.ttf",
  "icon_directory": "my-theme",
  "replacements": [
    {
      "codepoint": "U+F024B",
      "sample": "folder_close",
      "svg": "folder.svg",
      "match": "exact"
    }
  ]
}
```

- `source_font` is the Nerd Font Symbols source font to patch.
- `output_font` is the generated font filename.
- `icon_directory` is the directory containing your theme's SVG files, relative
  to this repository (or an absolute path).
- `replacements` lists the icons to replace. Each item needs a Nerd Font
  `codepoint` (written as `U+...`) and an SVG filename relative to
  `icon_directory`.
- `sample` and `match` are optional documentation fields. Use them to record
  the icon's intended use and whether the SVG is an exact match or a fallback.

Run the builder with FontForge:

```sh
fontforge -script nerd-path.py my-theme.json
```

The builder expects FontForge plus `rsvg-convert`, ImageMagick (`magick`), and
`potrace`. It converts each SVG into an outline, fits it into the original
Nerd Font glyph cell, and writes the font named by `output_font`.

> This project was coded this heavily using AI.
