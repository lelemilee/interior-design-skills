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

Do this once per working folder. Make a tools folder in it (for example `home-tools`). Both skills can share one folder. For each file in `references/code/`, save its one code block under the file name in its title, exactly as written, and copy `assets/styles.json` into the same folder. Check that each saved file has the line count given above its code block, then ask Python to compile each `.py` file in the folder (its `py_compile` module does this). No errors means the files are complete.

## What you need

One of these:
- **Blender 4.2 or newer** on the computer, or
- the **bpy** module (Blender as a Python module; it works with one specific Python version only, so check which one first), or
- a **Blender MCP** connection that can run Python inside a running Blender. The person can then see and edit the scene.

If none is there, tell the person which one you would suggest and let them set it up.

No add-ons or texture files are needed. Every material is procedural.

## Render

`render_room.py` runs in Blender's Python. Load it with Python's `runpy.run_path` and call its `render` function with keyword arguments: always `plan` (the plan JSON path), `style` and `out` (a folder for the pictures), plus any from the table below. Use absolute paths. It returns the paths of the pictures it wrote. Three ways to reach Blender's Python:

- **Blender, no window:** write a short Python file that does the load and the call, then start Blender in background mode with that file as its Python script.
- **bpy module:** do the load and the call in the Python that has bpy.
- **Blender MCP:** do the load and the call inside the running Blender. Pass `build_only=True` the first time.

`build_only=True` builds the scene without rendering, so the person can look around in the viewport. Leave it out to render. Each call clears the scene first, so warn the person before using it in a Blender file they care about.

| Argument | Meaning |
|---|---|
| `style` | `japandi`, `wabi`, `mid`, `scandi`, `dark`, `luxe` or `colour` |
| `camera` | name of one camera from the plan to render (default: all of them) |
| `overview=True` | whole plan from above with the ceiling off, like a doll's house |
| `evening=True` | dusk sky, warm lamps, pendant and fan lights on |
| `flat=True` | material flat lay (paint, wood, fabric, floor, rug, metal, accent chips) instead of a room |
| `hide` | list of furniture layer names to leave out |
| `size` | width and height in pixels, default (1200, 800) |
| `samples` | default 96. More samples means less noise and a slower render |
| `exposure` | darker or brighter in stops, for example -0.3 |
| `save_blend` | a Blender file path, to keep the scene and open it later |

The pictures are PNG files in the `out` folder, named with the style key, a dash and the camera name (for example `japandi-living`, plus `-evening` for evening ones), or the style key with `-overview` or `-flat`.

## Workflow

1. Get or make the plan JSON. Check there is a camera per room you care about; if not, add one (`from` in a corner at 1.5 m, `look` across the room).
2. Do a quick draft first with `size=(600, 400)` and `samples=24`. Look at every picture before going further. Check that nothing is floating, blocking the camera or poking through a wall.
3. Render the styles the person picked, then the final size (1200x800 at 96 samples takes a few minutes per picture on a laptop CPU).
4. Offer an evening version of their favourite and the flat lay for the shortlist.
5. Make the board: in plain Python, load `build_board.py` the same way and call its `build` function with the pictures folder, a new HTML file path and `title`. Add `embed=True` for a single file that can be sent around.

## Be honest about what it is

These are quick mood pictures from box-like furniture and procedural materials. They show colour, light and layout well. They do not show real products, exact textures or prices. Say that when sharing, and suggest testing paint and samples in the real room before buying.
