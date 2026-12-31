---
name: floor-plan-to-3d
description: Turn a floor plan (a picture, PDF, sketch or a list of room sizes) into a measured plan JSON and an interactive 3D model that opens in a browser. Use when someone shares a floor plan or room measurements and wants a 3D model, a layout check, furniture placement, or wants to try layouts before a move or renovation. Pairs with blender-interior-render for realistic style renders.
---

# Floor plan to 3D

Turn a floor plan into a plan JSON (walls, openings, rooms, furniture, cameras) and a 3D model the person can spin around in a browser. The plan JSON is also the input for the `blender-interior-render` skill.

## Files

- `references/plan-format.md`: the plan JSON format. Read it before writing a plan.
- `assets/sample-plan.json`: a complete made-up two-bedroom example. Copy its shape.
- `references/code/make-viewer.md`: code for `make_viewer.py`, plan JSON to a single HTML file with a three.js 3D model.
- `references/code/viewer-template.md`: the viewer page `viewer-template.html` that `make_viewer.py` fills in.
- `references/code/overlay-check.md`: code for `overlay_check.py`, which draws the plan on top of the source picture to check alignment, or draws a clean plan picture. Needs Pillow.
- `references/code/layout-check.md`: code for `layout_check.py`, which lists what would not work in a real home.

## Prepare the tools

Do this once per working folder. Make a tools folder in it (for example `home-tools`). Both skills can share one folder. For each file in `references/code/`, save its one code block under the file name in its title, exactly as written. In `viewer-template.html`, replace the two three.js placeholders as described in `references/code/viewer-template.md`. Check that each saved file has the line count given above its code block, then ask Python to compile each `.py` file in the folder (its `py_compile` module does this). No errors means the files are complete.

## Workflow

1. **Read the plan.** Look for written sizes first (room labels like 3.6 x 4.2 m, or a total area). If there are none, find the scale from something with a standard size and say which one you used:
   - Internal doors are usually 0.8 to 0.9 m wide, entrance doors 0.9 to 1.0 m.
   - A single bed is about 0.9 x 1.9 m, a queen about 1.5 x 1.9 m.
   - Kitchen counters are about 0.6 m deep.
   Say plainly that sizes from a picture are estimates, and ask for one measured wall if the result will be used for buying furniture.
2. **Write the plan JSON** following `references/plan-format.md`. Put the origin where the centre lines of the top and left outer walls meet, x to the right, y down the page, in metres. Mark load-bearing or outer walls with `"structural": true`.
3. **Check it against the picture.** In Python, load `overlay_check.py` with the run_path function of Python's runpy module and call its `draw` function with the plan JSON path, a new PNG file path for the check picture, `picture` (the plan picture, PNG or JPEG), `scale` (the picture's pixels per metre) and `origin` (the pixel x and y where plan point 0, 0 sits, given as two numbers). To find the scale, measure in pixels something with a written length and divide by that length in metres. Use its drawn dimension line if there is one. Otherwise measure between the middles of the two walls' dark runs (with Pillow, along a row or column), since plan lengths run along wall centre lines. The origin is the pixel at the middle of the top and left outer walls' thickness. Then look at the check picture. Walls are red, windows blue, doors orange. Room names sit on pale cards and the scale bar sits in the lower left corner, so they read over the picture's own text. Fix the JSON until the lines sit on the walls in the picture. Show the person the overlay when you are not sure about a wall.
4. **Place furniture** with real sizes (`w` across the front, `d` front to back) and a `facing` direction. Put alternative ideas on a `layer` (for example "Guest bed" vs "Work from home") so they can be switched on and off. Then load `layout_check.py` the same way and call its `check` function with the plan JSON path. It lists doors that hit furniture, places too tight to cook, open a wardrobe or walk through, blocked windows, and anything it could not check. Fix the problems or tell the person about them. The distances are comfort guidelines, not building rules.
5. **Make the 3D model:** load `make_viewer.py` the same way and call its `build` function with the plan JSON path and a new HTML file path. It stops with a list of problems if a wall or room is incomplete or an opening does not fit its wall. The page has 3D and top views, a button per room, wall and label toggles, and a checkbox per layer. On a phone the controls sit at the bottom and the model fits in the space above them. It loads three.js from the CDN you chose when preparing the tools, so it needs internet. Where the app can show HTML (an artifact or preview), show it there; otherwise hand over the file.
6. **Iterate.** Move things in the JSON and rebuild. When the layout feels right, offer realistic renders with `blender-interior-render`.

A clean drawing of the plan (no source picture) is handy for sharing: call `draw` with only the plan JSON path and a new PNG file path.

## Good habits

- Keep sizes honest. Round to 5 cm and say what you guessed.
- Ask before assuming what a room is for, and keep the person's own room names.
- Real floor plans often show an address, unit number or the seller's contact details. Leave those out of the JSON and suggest cropping them before sharing pictures.
- A plan JSON is a planning aid, not a construction drawing. Say so when someone is about to knock down a wall or order built-ins.
