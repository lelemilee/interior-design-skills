# Plan JSON format

All lengths are in metres. The origin is where the centre lines of the top and left outer walls meet. x runs to the right, y runs down the page (like reading a drawing). See `../assets/sample-plan.json` for a full example.

```json
{
  "name": "Sample two-bedroom apartment",
  "note": "Anything worth remembering, such as which sizes are guesses.",
  "ceiling": 2.6,
  "walls": [ ... ],
  "rooms": [ ... ],
  "furniture": [ ... ],
  "cameras": [ ... ]
}
```

## walls

Each wall is a straight centre line with a thickness.

| Field | Meaning |
|---|---|
| `from`, `to` | `[x, y]` ends of the centre line |
| `thickness` | wall thickness, about 0.2 for outer walls and 0.1 for partitions |
| `structural` | `true` for outer or load-bearing walls. Only these get window daylight and front doors in renders |
| `openings` | list of windows, doors and plain openings |

Opening fields:

| Field | Meaning |
|---|---|
| `kind` | `window`, `door` or `opening` |
| `at` | distance from the wall's `from` end to the start of the opening, whichever way the wall runs. On a wall drawn from x 6 to x 2, an opening at 1 starts at x 5 |
| `width` | opening width |
| `sill` | windows only: height of the bottom edge (default 0.9) |
| `head` | height of the top edge (default 2.1) |
| `opens_into` | doors only, optional: name of the room the door swings into. Without it the tools pick a side that is free |
| `hinge` | doors only, optional: `start` or `end`, the end of the door that holds the hinges, counted along the wall like `at` |

Walls may overlap at corners; the tools extend each wall by half its thickness so corners close.

## rooms

| Field | Meaning |
|---|---|
| `name` | room name shown in the viewer and used for cameras |
| `polygon` | list of `[x, y]` corners, in order. Use the inside of the walls or the centre lines, just be consistent |
| `floor` | `cement`, `wood`, `tile` or `carpet` |

## furniture

| Field | Meaning |
|---|---|
| `type` | one of the types below. Unknown types render as a plain box |
| `at` | `[x, y]` centre of the item on the floor |
| `w` | width across the front. Optional for `chair`, `plant` and `floor_lamp`, which have default sizes in renders. `pendant` and `ceiling_fan` ignore it |
| `d` | depth, front to back. Optional for the same three types, and ignored by `pendant` and `ceiling_fan` |
| `facing` | which way the front faces: `N` (up the page), `S`, `E` or `W`. Default `S` |
| `room` | room name, for your own reference |
| `layer` | optional group name, so alternatives can be switched on and off |
| `seats` | `dining_table` only: number of chairs (default 4) |

Types: `sofa`, `pillows` (accent cushions; give it the same `at`, `w`, `d`, `facing` as the sofa), `rug`, `coffee_table`, `side_table`, `floor_lamp`, `plant`, `tv_console` (also builds the TV and the feature wall behind it), `counter` (kitchen run with upper cabinets), `island` (with stools), `dining_table`, `pendant`, `ceiling_fan`, `bed`, `wardrobe`, `vanity`, `desk`, `chair`, `daybed`.

Typical sizes: sofa 2.0 to 2.6 x 0.95, coffee table 0.9 to 1.2, dining table for 4 1.4 to 1.6 x 0.9, queen bed 1.6 x 2.1 including frame, wardrobe depth 0.6, desk 1.2 to 1.6 x 0.6.

Facing tips: a sofa faces the TV, a bed faces away from its headboard wall, a counter faces away from the wall it stands on, a wardrobe faces into the room.

## cameras

Used by `blender-interior-render`. If there are none, it makes one per room, in a corner clear of furniture.

| Field | Meaning |
|---|---|
| `name` | short name, used in output file names |
| `from` | `[x, y, height]` of the camera. 1.5 to 1.6 m is eye level |
| `look` | `[x, y, height]` point the camera looks at |
| `lens` | focal length in mm. 16 to 20 shows a whole room |

Good cameras stand in a corner or doorway and look across the room diagonally, with a window to one side.
