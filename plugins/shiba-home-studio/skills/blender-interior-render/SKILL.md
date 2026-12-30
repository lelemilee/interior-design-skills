---
name: blender-interior-render
description: Render a floor plan JSON as interior design pictures in Blender, in seven style presets (Japandi, wabi-sabi, mid-century modern, Scandinavian, dark and moody, modern luxe, soft colour), by day or in the evening, plus a whole-home overview, material flat lays and a mood board page comparing the styles. Use when someone wants to see how their room or home could look, compare interior styles, or render a layout in Blender, headless or through a Blender MCP connection.
---

# Blender interior render

Build a room scene in Blender from a plan JSON and render it in a chosen style. The plan comes from the `floor-plan-to-3d` skill (see its `references/plan-format.md`). A made-up sample is in `assets/sample-plan.json`.

## Files

- `references/code/render-room.md`: code for `render_room.py`, which builds the scene (walls with windows and doors, floors, furniture, lights, cameras) and renders with Cycles.
- `references/code/build-board.md`: code for `build_board.py`, which makes a mood board HTML page from the renders.
- `assets/styles.json`: the seven style presets: colours, furniture shapes, materials and a short description of each.
- `references/tuning.md`: lighting, cameras, adding a style, and fixing common problems.

## Set up the tools

Do this once per working folder. Make a tools folder in it (for example `home-tools`). For each file in `references/code/`, save its one code block under the file name in its title, exactly as written, and copy `assets/styles.json` into the same folder. Check that each saved file has the line count given above its code block, then run:
```
python -m py_compile home-tools/*.py
```
No output means the Python files are complete.

## What you need

One of these:
- **Blender 4.2 or newer** installed (`blender` on the path), or
- the **bpy** Python package from PyPI (see https://pypi.org/project/bpy/ for the Python version it needs), or
- a **Blender MCP** connection that can run Python inside a running Blender (for example the open source blender-mcp add-on). The person can then see and edit the scene.

No add-ons, textures or downloads are needed. Every material is procedural.

## Render

Headless with Blender:
```
blender -b -P home-tools/render_room.py -- --plan plan.json --style japandi --out renders
```
With the bpy package:
```
python home-tools/render_room.py --plan plan.json --style japandi --out renders
```
Through a Blender MCP connection, run this code in Blender (use absolute paths):
```python
import runpy
ns = runpy.run_path("/abs/path/home-tools/render_room.py", run_name="render_room")
ns["main"](["--plan", "/abs/path/plan.json", "--style", "wabi", "--build-only"])
```
`--build-only` builds the scene without rendering, so the person can look around in the viewport. Drop it to render. Each run clears the scene first, so warn the person before running it in a Blender file they care about.

Options:

| Option | Meaning |
|---|---|
| `--style` | `japandi`, `wabi`, `mid`, `scandi`, `dark`, `luxe` or `colour` |
| `--camera NAME` | render one camera from the plan (default: all of them) |
| `--overview` | whole plan from above with the ceiling off, like a doll's house |
| `--evening` | dusk sky, warm lamps, pendant and fan lights on |
| `--flat` | material flat lay (paint, wood, fabric, floor, rug, metal, accent chips) instead of a room |
| `--hide LAYER` | hide a furniture layer, repeatable |
| `--size 1200x800` | output size in pixels |
| `--samples 96` | more samples means less noise and a slower render |
| `--exposure -0.3` | darker or brighter, in stops |
| `--save-blend file.blend` | keep the scene to open in Blender later |

Output files are PNG pictures in the `--out` folder, named `<style>-<camera>` (plus `-evening`), `<style>-overview` and `<style>-flat`.

## Workflow

1. Get or make the plan JSON. Check there is a camera per room you care about; if not, add one (`from` in a corner at 1.5 m, `look` across the room).
2. Do a quick draft first: `--size 600x400 --samples 24`. Look at every picture before going further. Check that nothing is floating, blocking the camera or poking through a wall.
3. Render the styles the person picked, then the final size (1200x800 at 96 samples takes a few minutes per picture on a laptop CPU).
4. Offer an evening version of their favourite and the flat lay for the shortlist.
5. Make the board: `python home-tools/build_board.py --renders renders --out board.html --title "Style ideas"`. Add `--embed` for a single file that can be sent around.

## Be honest about what it is

These are quick mood pictures from box-like furniture and procedural materials. They show colour, light and layout well. They do not show real products, exact textures or prices. Say that when sharing, and suggest testing paint and samples in the real room before buying.
