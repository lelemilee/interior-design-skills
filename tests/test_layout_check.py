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

    def test_layer_names_must_be_a_list(self):
        with self.assertRaises(TypeError):
            self.check(self.room(), hide="Guests")


if __name__ == "__main__":
    unittest.main()
