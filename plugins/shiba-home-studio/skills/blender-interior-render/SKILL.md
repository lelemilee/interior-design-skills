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

## Prepare the tools

Do this once per working folder. Make a tools folder in it (for example `home-tools`). Both skills can share one folder. For each file in `references/code/`, save its one code block under the file name in its title, exactly as written, and copy `assets/styles.json` into the same folder. Check that each saved file has the line count given above its code block, then ask Python to compile each `.py` file in the folder (its `py_compile` module does this). No errors means the files are complete.

## What you need

One of these:
- **Blender 4.2 or newer** on the computer, or
- the **bpy** module (Blender as a Python module; it works with one specific Python version only, so check which one first), or
- a **Blender MCP** connection that can run Python inside a running Blender. The person can then see and edit the scene.

If none is there, tell the person which one you would suggest and let them add it.

No add-ons or texture files are needed. Every material is procedural.

## Render

The render tool runs in Blender's Python. Load `render_room.py` with the run_path function of Python's runpy module and call its render function with keyword arguments. Always pass the plan JSON path, the style key and a folder for the pictures, as absolute paths, because the default folder depends on where Blender was started. It returns the paths of the pictures it wrote. There are three ways to reach Blender's Python:

- **Blender with no window:** put the load and the call in a short Python file, and have Blender run that file in background mode.
- **The bpy module:** do the load and the call in the Python that has bpy.
- **Blender MCP:** do the load and the call inside the running Blender. The first time, ask for the scene to be built only, so the person can look around in the viewport before any render.

Each call clears the scene first, so warn the person before using it in a Blender file they care about.

The render function near the end of `render_room.py` lists every option by its exact name. Each name below is that option's name in lower case, with an underscore where it has two words:

- **Plan:** the plan JSON path.
- **Out:** the folder for the pictures. It is made if missing.
- **Style:** the style key, one of japandi, wabi, mid, scandi, dark, luxe or colour.
- **Styles:** another styles file to use in place of the one beside the tool. Leave it out normally.
- **Camera:** the name of one camera, exactly as the plan writes it, or a list of names to render several in that order. When the plan has no cameras, each room gets one named like its picture file, such as living-dining. Leave it out to render every camera.
- **Overview:** the whole plan from above with the ceiling off, like a doll's house.
- **Evening:** a dusk sky, warm lamps, and the pendant and fan lights on.
- **Flat:** a flat lay of material samples (paint, wood, fabric, floor, rug, metal and accent chips) instead of a room.
- **Hide:** a list of furniture layer names to leave out.
- **Size:** width and height in pixels, as two numbers. The default is 1200 by 800. A flat lay keeps the width and makes the height seven tenths of it.
- **Samples:** the default is 96. More samples means less noise and a slower render.
- **Exposure:** darker or brighter in stops. A small negative number such as minus 0.3 darkens a bright style.
- **Build only:** builds the scene without rendering.
- **Save blend:** a Blender file path, to keep the scene and open it later.

The pictures are PNG files in the pictures folder. Each is named with the style key, a dash and the camera name in lower case with anything other than letters and digits turned into dashes, such as japandi-living-dining for a room called Living / Dining, with evening added at the end for evening ones. A name with no letters or digits becomes view and its number, and a repeated name gets a dash and the next number (2, 3 and so on), counting only the cameras in that call. An overview or a flat lay uses the word overview or flat in place of the camera name.

## Workflow

1. Get or make the plan JSON. Check there is a camera per room you care about; if not, add them, one for every room you want, because any camera in the plan replaces all the automatic ones (each standing at 1.5 m in a corner clear of furniture and looking across the room). If the person can say which way the plan faces and which city the home is in, add the site described in the plan format, so daytime pictures show its real sun.
2. Do a quick draft first, at 600 by 400 pixels with 24 samples. Look at every picture before going further. Check that nothing is floating, blocking the camera or poking through a wall.
3. Render the styles the person picked, then the final size (1200 by 800 at 96 samples takes a few minutes per picture on a laptop CPU).
4. Offer an evening version of their favourite and the flat lay for the shortlist.
5. Make the board: in plain Python, load `build_board.py` the same way and call its build function with the pictures folder, a new HTML file path and a short title. Ask it to embed the pictures for a single file that can be sent around.

## Be honest about what it is

These are quick mood pictures from box-like furniture and procedural materials. They show colour, light and layout well. They do not show real products, exact textures or prices. Say that when sharing, and suggest testing paint and samples in the real room before buying.
