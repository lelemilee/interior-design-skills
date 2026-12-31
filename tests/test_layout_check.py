import copy
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SKILL = ROOT.parent / "plugins" / "shiba-home-studio" / "skills" / "floor-plan-to-3d"
DOC = SKILL / "references" / "code" / "layout-check.md"
SAMPLE = SKILL / "assets" / "sample-plan.json"


def load():
    code = DOC.read_text(encoding="utf-8").split("```python\n", 1)[1].split("\n```", 1)[0]
    space = {}
    exec(compile(code, str(DOC), "exec"), space)
    return space


def plan(name):
    return json.loads((ROOT / "plans" / (name + ".json")).read_text(encoding="utf-8"))


def piece(p, kind):
    return next(f for f in p["furniture"] if f["type"] == kind)


# One empty room, 4 by 3 metres, with a door to the outside in the bottom wall.
ROOM = {"walls": [{"from": [0, 0], "to": [4, 0], "structural": True}, {"from": [4, 0], "to": [4, 3], "structural": True},
                  {"from": [4, 3], "to": [0, 3], "structural": True,
                   "openings": [{"kind": "door", "at": 2.5, "width": 0.9}]},
                  {"from": [0, 3], "to": [0, 0], "structural": True}],
        "rooms": [{"name": "Room", "polygon": [[0, 0], [4, 0], [4, 3], [0, 3]]}], "furniture": []}


class LayoutCheck(unittest.TestCase):
    def setUp(self):
        self.space = load()
        self.check = self.space["check"]

    def kinds(self, p, level="problem"):
        return {(r["about"], r["room"]) for r in self.check(p) if r["level"] == level}

    def room(self, *furniture):
        return dict(copy.deepcopy(ROOM), furniture=list(furniture))

    def test_sample_plan_has_nothing_to_fix(self):
        self.assertEqual(self.check(SAMPLE), [])

    def test_sample_wardrobe_by_the_door_is_caught(self):
        p = json.loads(SAMPLE.read_text(encoding="utf-8"))
        piece(p, "wardrobe").update(at=[6.58, 1.6], w=2.4)
        self.assertIn(("door", "Main bedroom"), self.kinds(p))
        # The same without the plan saying which way the door opens.
        for w in p["walls"]:
            for o in w.get("openings", []):
                o.pop("opens_into", None), o.pop("hinge", None)
        self.assertIn(("door", "Main bedroom"), self.kinds(p))

    def test_island_too_close_to_the_counter(self):
        p = json.loads(SAMPLE.read_text(encoding="utf-8"))
        piece(p, "island").update(at=[1.9, 5.85], w=2.0, d=0.9)
        self.assertEqual(self.kinds(p), {("space", "Kitchen and dining")})

    def test_other_shapes_of_home(self):
        for name, problems in (("studio", {("space", "Studio")}), ("slanted-wall", {("window", "Bedroom")})):
            with self.subTest(name):
                self.assertEqual(self.kinds(plan(name)), problems)
                self.assertEqual(self.check(plan(name + "-fixed")), [])

    def test_piece_against_a_slanted_wall(self):
        p = plan("slanted-wall-fixed")
        plant = piece(p, "plant")
        plant["at"] = [1.15, 1.15]  # clear of the wall, though inside the box around it
        self.assertEqual(self.kinds(p), set())
        plant["at"] = [1.05, 1.05]
        self.assertEqual(self.kinds(p), {("overlap", "Living")})

    def test_pieces_in_the_same_place_or_outside(self):
        desk = {"type": "desk", "at": [3.0, 0.4], "w": 1.4, "d": 0.6}
        self.assertEqual(self.kinds(self.room(desk, {"type": "plant", "at": [3.0, 0.4]})), {("overlap", "Room")})
        self.assertEqual(self.kinds(self.room({"type": "plant", "at": [9, 9], "room": "Room"})), {("overlap", "Room")})
        # A chair pushed under its desk is where it should be.
        self.assertEqual(self.check(self.room(desk, {"type": "chair", "at": [3.0, 0.8]})), [])

    def test_layers_are_alternatives(self):
        bed = {"type": "daybed", "at": [3.0, 0.6], "w": 1.8, "d": 0.9, "layer": "Guests"}
        desk = {"type": "desk", "at": [3.0, 0.45], "w": 1.4, "d": 0.6, "layer": "Work"}
        self.assertEqual(self.check(self.room(bed, desk)), [])
        del desk["layer"]
        self.assertIn(("overlap", "Room"), self.kinds(self.room(bed, desk)))
        self.assertEqual(self.check(self.room(bed, desk), hide=["Guests"]), [])

    def test_corner_kitchen_is_not_a_tight_aisle(self):
        p = self.room({"type": "counter", "at": [2.7, 0.4], "w": 2.4, "d": 0.6, "facing": "S"},
                      {"type": "counter", "at": [3.6, 1.6], "w": 1.8, "d": 0.6, "facing": "W"})
        self.assertEqual(self.check(p), [])

    def test_small_bed_may_stand_against_a_wall(self):
        bed = {"type": "bed", "at": [2.9, 0.6], "w": 0.95, "d": 2.0, "facing": "W"}
        self.assertEqual(self.check(self.room(bed)), [])
        bed.update(at=[2.9, 0.9], w=1.6)
        self.assertEqual(self.kinds(self.room(bed)), {("space", "Room")})

    def test_blocked_room_is_caught(self):
        p = plan("slanted-wall-fixed")
        p["furniture"].append({"type": "shelf", "at": [4.95, 2.5], "w": 1.3, "d": 0.6, "facing": "W"})
        self.assertIn(("walk", "Bedroom"), self.kinds(p))

    def test_says_what_it_could_not_check(self):
        self.assertEqual(self.kinds(self.room(), "not checked"), {("furniture", "home")})
        p = self.room({"type": "plant", "at": [3, 1]})
        p["walls"][2]["openings"] = []
        self.assertEqual(self.kinds(p, "not checked"), {("walk", "home")})
        p = self.room({"type": "plant", "at": [3, 1]})
        p["walls"][2]["openings"][0]["opens_into"] = "Garden"
        self.assertEqual(self.kinds(p, "not checked"), {("door", "home")})
        self.assertEqual(self.kinds(dict(p, rooms=[])), set())

    def flat(self, rooms, doors, *furniture, deep=3):
        """Rooms side by side, given as name and width. doors are (room to its left, at, width), or None for no room."""
        ends = [0]
        for _, wide in rooms:
            ends.append(ends[-1] + wide)
        far = ends[-1]
        opened = lambda place: [{"kind": "door", "at": at, "width": wide} for p, at, wide in doors if p == place]
        walls = [{"from": a, "to": b, "thickness": 0.2, "structural": True, "openings": opened(side)} for a, b, side in (
            ([0, 0], [far, 0], "top"), ([far, 0], [far, deep], "right"), ([0, deep], [far, deep], "bottom"), ([0, 0], [0, deep], "left"))]
        walls += [{"from": [x, 0], "to": [x, deep], "thickness": 0.1, "openings": opened(i)} for i, x in enumerate(ends[1:-1])]
        return {"walls": walls, "furniture": list(furniture),
                "rooms": [{"name": n, "polygon": [[a, 0], [b, 0], [b, deep], [a, deep]]} for (n, _), a, b in zip(rooms, ends, ends[1:])]}

    def box(self, *furniture, doors=()):
        return self.flat([("Room", 5)], [("bottom", 3, 0.9), *doors], *furniture, deep=4)

    def test_garden_door_is_not_mistaken_for_the_front_door(self):
        # A sofa stands across the garden door, which is fine as long as the front door is clear.
        sofa = {"type": "sofa", "at": [1.5, 0.65], "w": 2.0, "d": 0.9, "facing": "S"}
        p = self.box(sofa, doors=[("top", 1, 0.9)])
        for walls in (p["walls"], p["walls"][::-1]):
            self.assertNotIn(("walk", "Room"), self.kinds(dict(p, walls=walls)))

    def test_second_outer_door_does_not_hide_a_blocked_room(self):
        # The bedroom has a balcony door, though its own door is behind a full height shelf.
        shelf = {"type": "shelf", "at": [3.6, 1.4], "w": 2.4, "d": 0.6, "facing": "W"}
        p = self.flat([("Living", 4), ("Bedroom", 3), ("Study", 3)],
                      [("bottom", 0.5, 0.9), ("top", 5, 0.9), (0, 1.0, 0.8), (1, 1.0, 0.8)], shelf)
        self.assertIn("walk", {about for about, _ in self.kinds(p)})

    def test_balcony_door_does_not_hide_a_blocked_entrance(self):
        # A wardrobe closes off the whole hall. The balcony door on the far side is no way around it.
        wardrobe = {"type": "wardrobe", "at": [1.7, 1.5], "w": 2.8, "d": 0.4, "facing": "E"}
        p = self.flat([("Hall", 3), ("Living", 6)], [("left", 1, 0.9), ("right", 1, 0.9), (0, 1.0, 1.0)], wardrobe)
        for walls in (p["walls"], p["walls"][::-1]):
            self.assertIn(("walk", "Hall"), self.kinds(dict(p, walls=walls), "not checked"))
        # With no other way in, it is plainly a problem.
        p["walls"][1]["openings"] = []
        self.assertIn(("walk", "Living"), self.kinds(p))

    def test_blocked_yard_door_does_not_fail_every_room(self):
        shelf = {"type": "shelf", "at": [8.4, 1.5], "w": 2.0, "d": 0.4, "facing": "W"}
        p = self.flat([("Living", 6), ("Hall", 3)], [("bottom", 1, 0.9), ("right", 1, 0.9), (0, 1.0, 0.9)], shelf)
        self.assertNotIn("walk", {about for about, _ in self.kinds(p)})

    def test_sliding_door_between_a_room_and_a_hall(self):
        sofa = {"type": "sofa", "at": [4.2, 1.6], "w": 1.6, "d": 0.8, "facing": "E"}
        p = self.flat([("Hall", 3), ("Living", 6)], [("bottom", 0.5, 0.9), (0, 0.8, 1.8)], sofa, deep=4)
        self.assertNotIn("door", {about for about, _ in self.kinds(p)})
        self.assertIn(("door", "Living"), self.kinds(p, "not checked"))

    def test_garage_door_is_not_mistaken_for_the_front_door(self):
        p = self.flat([("Living", 6), ("Garage", 3)], [("bottom", 1, 0.9), ("bottom", 7, 0.9)], {"type": "plant", "at": [1, 1]})
        self.assertEqual(self.kinds(p), {("walk", "Garage")})
        bottom = p["walls"][2]
        bottom.update({"from": bottom["to"], "to": bottom["from"]})
        for o in bottom["openings"]:
            o["at"] = 9 - o["at"] - o["width"]
        self.assertEqual(self.kinds(p), {("walk", "Garage")})

    def test_island_too_close_to_one_end_is_not_a_peninsula(self):
        run = {"type": "counter", "at": [1.75, 0.4], "w": 3.3, "d": 0.6, "facing": "S"}
        island = {"type": "island", "at": [1.0, 1.2], "w": 1.8, "d": 0.8, "facing": "S"}
        self.assertIn(("space", "Room"), self.kinds(self.box(run, island)))

    def test_peninsula_or_fridge_at_the_end_of_a_counter_is_fine(self):
        for counter, other in ((2.0, {"type": "island", "at": [3.0, 1.4], "w": 1.4, "d": 0.8, "facing": "E"}),
                               (1.8, {"type": "fridge", "at": [0.45, 1.1], "w": 0.7, "d": 0.7, "facing": "E"})):
            run = {"type": "counter", "at": [counter, 0.4], "w": 3.0, "d": 0.6, "facing": "S"}
            with self.subTest(other["type"]):
                self.assertEqual(self.check(self.box(run, other)), [])
                # In the middle of the counter it is still in the way.
                self.assertIn(("space", "Room"), self.kinds(self.box(run, dict(other, at=[counter, other["at"][1]]))))

    def test_deep_fridge_in_the_corner_is_fine(self):
        run = {"type": "counter", "at": [2.1, 0.4], "w": 3.6, "d": 0.6, "facing": "S"}
        for w, d in ((0.6, 0.7), (0.7, 0.8), (0.9, 0.6)):
            fridge = {"type": "fridge", "at": [0.1 + d / 2, 0.71 + w / 2], "w": w, "d": d, "facing": "E"}
            self.assertEqual(self.check(self.box(run, fridge)), [], (w, d))

    def test_wall_with_no_length_is_skipped(self):
        p = self.box({"type": "plant", "at": [1, 1]})
        p["walls"].append({"from": [1, 1], "to": [1, 1]})
        self.assertEqual(self.check(p), [])

    def test_unknown_facing_counts_as_south_like_the_renders(self):
        for facing in ("s", None, "S"):
            sofa = {"type": "sofa", "at": [2.0, 0.6], "w": 2.0, "d": 0.9, "facing": facing}
            desk = {"type": "desk", "at": [2.0, 1.4], "w": 1.4, "d": 0.6, "facing": facing}
            self.assertEqual(self.check(self.box(sofa)), [])
            self.assertEqual(self.kinds(self.box(sofa, desk)), set())

    def test_wide_door_opens_as_two_leaves(self):
        sofa = {"type": "sofa", "at": [2, 1.9], "w": 2.0, "d": 0.9, "facing": "N"}
        self.assertEqual(self.check(self.box(sofa, doors=[("top", 1, 1.8)])), [])
        # Closer by, it depends on whether the door slides, unless the plan says that it swings in.
        sofa["at"] = [2, 1.0]
        p = self.box(sofa, doors=[("top", 1, 1.8)])
        self.assertIn(("door", "Room"), self.kinds(p, "not checked"))
        self.assertNotIn(("door", "Room"), self.kinds(p))
        p["walls"][0]["openings"][0]["opens_into"] = "Room"
        self.assertIn(("door", "Room"), self.kinds(p))

    def test_rooms_with_the_same_name_are_told_apart(self):
        p = self.flat([("Hall", 3), ("Bedroom", 3), ("Bedroom", 3)], [("bottom", 1, 0.9), (0, 1.0, 0.8)])
        walk = [r for r in self.check(p) if r["about"] == "walk"]
        self.assertEqual([r["at"] for r in walk], [[7.5, 1.5]])

    def test_centre_room_is_not_an_entrance(self):
        wardrobe = {"type": "wardrobe", "at": [4.4, 1.4], "w": 1.8, "d": 0.6, "facing": "E"}
        rooms = lambda name: self.flat([(name, 4), ("Bedroom", 3)], [("bottom", 5.5, 0.9), (0, 1.0, 0.8)], wardrobe)
        self.assertNotIn("door", {about for about, _ in self.kinds(rooms("Centre room"))})
        self.assertIn(("door", "Bedroom"), self.kinds(rooms("Entrance hall")))

    def test_store_door_opens_outward(self):
        doors = [("bottom", 1, 0.9), (0, 1.0, 0.8)]
        for name in ("Bedroom", "Hall"):
            self.assertNotIn("door", {about for about, _ in self.kinds(self.flat([(name, 4), ("Store", 0.7)], doors))})
        p = self.flat([("Bedroom", 4), ("Store", 0.7)], doors)
        p["walls"][-1]["openings"][0]["opens_into"] = "Store"
        self.assertIn(("door", "Store"), self.kinds(p))

    def test_layer_names_must_be_a_list(self):
        with self.assertRaises(TypeError):
            self.check(self.room(), hide="Guests")


if __name__ == "__main__":
    unittest.main()
