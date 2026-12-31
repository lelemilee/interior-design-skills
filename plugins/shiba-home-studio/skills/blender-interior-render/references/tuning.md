# Tuning and troubleshooting

## Lighting

- When the plan has a `site`, daytime pictures use a real sky and the sun where it stands at that place, date and time. Exposure and white balance are set for each picture, as a camera does. The buildings outside are made up. A room with no window gets its ceiling light on.
- Without a `site`, and in every overview, the tool uses studio light. The studio light comes from a sun lamp, a pale sky colour and one area light just inside each window of a `structural` wall. Their strength is 30 watts per square metre of window, set by the window constant in the lighting constants near the top of `render_room.py`. The sun shines in through the biggest window (in an overview of a plan with a `site`, from its real direction), and the glass lets it through, so sunlit patches fall on the floor.
- Each room also gets a soft ceiling fill, with a day and an evening constant beside the window one, so rooms without windows are not black.
- An evening render turns off the sun and window lights, makes the sky dark blue and switches on warm lights in the floor lamp, pendant and fan. Shades glow.
- Too bright or too dark: lower or raise the exposure first (for example by half a stop). Pale styles such as Scandinavian can look washed out by day; an exposure of minus 0.3 helps. Change the constants only if every picture is off.
- The view transform is AgX, which keeps bright windows from clipping to white.

## Cameras

- A camera that looks slightly up or down stays level and shifts its picture instead, so walls stand upright. A steep look, more than about one third, tilts the camera.
- Wide lenses (16 to 20 mm) show a whole room but stretch the edges. 24 to 28 mm looks more natural for a corner.
- Keep the camera at 1.4 to 1.6 m and look slightly down (look point around 0.8 to 1.0 m).
- The camera made for each room stands in a corner clear of furniture, looks across the room and may miss the TV wall. To get a view of the TV console too, add cameras to the plan. Once the plan lists any camera, the automatic ones are gone, so list one for every room you want.
- If a wall or wardrobe fills half the picture, the camera is standing just behind it. Move it 0.3 m into the room.

## Adding or changing a style

Copy a block in `assets/styles.json` and change it:

- `colors`: hex colours for `wall`, `feature` (feature wall), `wood`, `fabric` (sofa), `metal`, `accent1`, `accent2` (cushions, art, throws), `rug`, `floor` (cement floors), `pad` (lamp shades), `blade` (fan blades), optional `ceiling`.
- `shapes`: `sofa` (`block`, `plump`, `frame`, `legs`), `table` (`wood`, `rock`, `tulip`, `drum`, `marble`), `lamp` (`paper`, `arc`, `tripod`, `mushroom`, `globe`), `rug` (`plain`, `rough`, `lines`, `geo`, `check`), and the flags `slats`, `flutes`, `feature_wall`, `two_tone`, `limewash`, `leather`, `shiny_metal`, `light_frames`.
- `label`, `tagline`, `palette`, `materials`, `furniture`, `lighting`: words for the mood board.

## Common problems

| Problem | Fix |
|---|---|
| Whole picture black by day | A camera in the plan is inside a piece of furniture, often a wardrobe in a corner. Move its from point clear of the furniture. The automatic cameras already keep clear |
| An error says the sun is down | The date and time in the `site` are at night there. Check the hours from UTC, pick another time, or ask for an evening picture |
| Black patches on a flat surface | Two faces sit exactly on the same plane. Move one piece by a few millimetres |
| Very noisy picture | Raise `samples`, or add light: rooms lit only by a small window are noisy |
| An inner door is drawn shut | It would hit furniture, a wall or a camera whichever way it opens, or it is wider than 1.2 m, which is taken as sliding or double. Move the piece, or say in the plan which room the door opens into and which end the hinge is |
| Furniture inside a wall | Its `at` plus half its depth runs past the wall. Remember `w` and `d` swap direction when `facing` is `E` or `W` |
| `ModuleNotFoundError: bmesh` | The code is not running in Blender's Python. Use Blender itself, or the `bpy` module, which includes `bmesh` |
| Render takes very long | Lower `size` and `samples` for drafts. Cycles uses the CPU unless a GPU is chosen in Blender's preferences |
