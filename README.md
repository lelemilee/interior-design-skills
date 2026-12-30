# Interior design skills for Claude

<img src="plugins/shiba-home-studio/.claude-plugin/icon.png" alt="Shiba Home Studio icon: a shiba in a navy beret with a pencil" width="96" align="right">

Plan a home with Claude, from a floor plan to a 3D model to interior design renders in Blender.

Shiba Home Studio is in the Claude plugin directory: [Add it in Claude](https://claude.ai/customize/plugins/id/e5b77fb6-998f-4b03-882d-c7b2873c96c0%40anthropic-plugin-directory?via=directory).

![Whole-home overview of the sample flat](docs/images/overview.jpg)

Two skills, packaged as one Claude plugin called Shiba Home Studio:

| Skill | What it does |
|---|---|
| `floor-plan-to-3d` | Reads a floor plan picture, sketch or room sizes, writes a measured plan JSON, checks it against the picture, and builds an interactive 3D model that opens in a browser |
| `blender-interior-render` | Renders the plan in Blender in seven styles, by day or in the evening, plus material flat lays and a mood board page |

All examples here use a made-up two-bedroom flat (`sample-plan.json`), not a real home.

## Screenshots

**1. Plan check.** `overlay_check.py` draws the plan JSON so you can compare it with the original plan before going 3D.

![Plan drawing of the sample flat with room names, areas and a 1 m scale bar](docs/images/plan-check.jpg)

**2. 3D viewer.** `make_viewer.py` turns the plan into one HTML file. Turn and zoom, jump to a room, switch to a top view, and toggle furniture options.

![3D floor plan viewer in a browser, showing the sample flat with room labels and areas](docs/images/viewer-3d.jpg)

![Top view in the 3D viewer](docs/images/viewer-top.jpg)

**3. Style board.** `build_board.py` puts every Blender render on one page so you can compare styles.

![Style board page listing seven styles with their feel and lighting, above the Japandi renders](docs/images/style-board.jpg)

## What it looks like

| Japandi | Mid-century modern |
|---|---|
| ![Japandi living room](docs/images/japandi.jpg) | ![Mid-century living room](docs/images/mid.jpg) |
| **Dark and moody** | **Soft colour** |
| ![Dark and moody living room](docs/images/dark.jpg) | ![Soft colour living room](docs/images/colour.jpg) |
| **Evening light** | **Material flat lay** |
| ![Mid-century living room in the evening](docs/images/mid-evening.jpg) | ![Wabi-sabi material flat lay](docs/images/wabi-flat.jpg) |

The other presets are wabi-sabi, Scandinavian and modern luxe. Every material is procedural, so there is nothing to download.

## Install

### From the Claude directory

Open [Shiba Home Studio in the Claude directory](https://claude.ai/customize/plugins/id/e5b77fb6-998f-4b03-882d-c7b2873c96c0%40anthropic-plugin-directory?via=directory) and add it. It's listed for Claude Code, Cowork and the Claude apps.

### Claude Code from this repo

```
/plugin marketplace add lelemilee/interior-design-skills
/plugin install shiba-home-studio@interior-design-skills
```

### Copy the skills by hand

Copy the two folders in `plugins/shiba-home-studio/skills/` into `~/.claude/skills/` (all projects) or `.claude/skills/` (one project).

### Upload one skill to a Claude app

Where your Claude app lets you add custom skills, zip one skill folder (for example `floor-plan-to-3d`) and upload it in the skills settings. Rendering needs Blender or the `bpy` package on the machine that runs the code, so the render skill works best in Claude Code or with a Blender MCP connection.

## Use it

Ask in your own words, for example:

- "Here's my floor plan. Turn it into a 3D model I can spin around."
- "Where can a 2.4 m sofa go in the living room?"
- "Render the living room in Japandi and mid-century, then show me the evening version of the one I pick."
- "Make a mood board comparing all seven styles."

The first time, Claude saves the tool code from the skill into a working folder and checks it, then runs the tools for you. You only need Python with Pillow, plus Blender or `bpy` for renders.

### Run the tools yourself

The tools ship as Markdown, so the plugin holds no scripts. Each file in a skill's `references/code/` folder has one code block. Save each block under the file name in its title, all in one folder (for example `home-tools`), and copy `blender-interior-render/assets/styles.json` there too. In `viewer-template.html`, replace `THREE_MODULE_URL` with the three.js 0.170.0 module file and `THREE_ADDONS_URL` with its `examples/jsm/` folder on a CDN, for example:

```
https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.js
https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/
```

Each tool is a Python function. From the folder that holds `home-tools`:

```python
import runpy

tools = "home-tools/"
viewer = runpy.run_path(tools + "make_viewer.py")
check = runpy.run_path(tools + "overlay_check.py")
board = runpy.run_path(tools + "build_board.py")

# 3D model in the browser
viewer["build"]("plan.json", "model.html")

# Plan drawing, or the plan drawn over your floor plan picture to check it lines up
check["draw"]("plan.json", "plan.png")
check["draw"]("plan.json", "check.png", picture="floorplan.png", scale=52, origin=(40, 35))

# Mood board, once the renders exist
board["build"]("renders", "board.html", title="My flat")
```

Renders run in Blender's Python. Save this as `render.py` and run `blender -b -P render.py`, or run it with plain `python` if you have the [bpy package](https://pypi.org/project/bpy/):

```python
import os, runpy

room = runpy.run_path(os.path.abspath("home-tools/render_room.py"))
room["render"](plan=os.path.abspath("plan.json"), style="japandi", out=os.path.abspath("renders"))
```

## Requirements

- Python 3.10 or newer. `overlay_check.py` needs Pillow 10.1 or newer.
- For renders: Blender 4.2 or newer, or the `bpy` package. Tested with Blender 5.3.
- The 3D model page loads three.js from a CDN, so it needs internet.

## Good to know

- Sizes read from a picture are estimates. Measure one wall before buying furniture.
- Renders are mood pictures with simple furniture shapes. Test real paint and samples before you buy.
- Real floor plans often show an address or unit number. Crop those out before sharing.
- Changing the plugin? Read [docs/directory-notes.md](docs/directory-notes.md) first. It lists what the Claude plugin directory accepts.

## License

MIT
