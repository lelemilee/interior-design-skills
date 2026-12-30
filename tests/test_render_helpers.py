import ast
import math
import unittest
from pathlib import Path

DOC = (Path(__file__).resolve().parent.parent / "plugins" / "shiba-home-studio" / "skills"
       / "blender-interior-render" / "references" / "code" / "render-room.md")
WANTED = {"DEFAULT_SIZE", "NOT_SOLID", "TALL", "footprint", "camera_spot", "pick_cameras", "sun_turn"}


def load(names=WANTED):
    """Take plain helpers out of the render tool's code block without loading Blender."""
    code = DOC.read_text(encoding="utf-8").split("```python\n", 1)[1].split("\n```", 1)[0]
    keep = []
    for n in ast.parse(code).body:
        if isinstance(n, ast.FunctionDef) and n.name in names:
            keep.append(n)
        elif isinstance(n, ast.Assign) and any(getattr(t, "id", None) in names for t in n.targets):
            keep.append(n)
    space = {"math": math}
    exec(compile(ast.Module(body=keep, type_ignores=[]), str(DOC), "exec"), space)
    return space


BEDROOM = [[6.2, 0], [10, 0], [10, 3.4], [6.2, 3.4]]


class CameraSpot(unittest.TestCase):
    def setUp(self):
        self.h = load()

    def blocked(self, spot, piece):
        x0, y0, x1, y1 = self.h["footprint"](piece)
        (fx, fy), (lx, ly) = spot
        n = math.hypot(lx - fx, ly - fy)
        return any(x0 <= fx + (lx - fx) * s / n <= x1 and y0 <= fy + (ly - fy) * s / n <= y1
                   for s in (0.0, 0.5, 1.0, 1.5))

    def test_empty_room_keeps_first_corner(self):
        self.assertEqual(self.h["camera_spot"](BEDROOM, []), ([6.5, 3.1], [9.5, 0.5]))

    def test_wardrobe_in_corner_is_avoided(self):
        wardrobe = {"type": "wardrobe", "at": [6.58, 2.6], "w": 1.6, "d": 0.6, "facing": "E"}
        spot = self.h["camera_spot"](BEDROOM, [wardrobe])
        self.assertFalse(self.blocked(spot, wardrobe))

    def test_wardrobe_by_the_view_is_avoided(self):
        wardrobe = {"type": "wardrobe", "at": [6.58, 1.6], "w": 2.4, "d": 0.6, "facing": "E"}
        spot = self.h["camera_spot"](BEDROOM, [wardrobe])
        self.assertFalse(self.blocked(spot, wardrobe))

    def test_rug_does_not_move_camera(self):
        rug = {"type": "rug", "at": [6.6, 3.0], "w": 2.0, "d": 2.0}
        self.assertEqual(self.h["camera_spot"](BEDROOM, [rug]), ([6.5, 3.1], [9.5, 0.5]))

    def test_full_room_still_gives_a_spot(self):
        walls = [{"type": "wardrobe", "at": [x, y], "w": 1.0, "d": 1.0}
                 for x in (6.6, 7.6, 8.6, 9.6) for y in (0.4, 1.4, 2.4, 3.0)]
        (fx, fy), _ = self.h["camera_spot"](BEDROOM, walls)
        self.assertTrue(6.2 <= fx <= 10 and 0 <= fy <= 3.4)


class PickCameras(unittest.TestCase):
    def setUp(self):
        self.pick = load()["pick_cameras"]
        self.cams = [{"name": n} for n in ("living", "kitchen", "bedroom")]

    def test_no_choice_gives_all(self):
        self.assertEqual(self.pick(self.cams, None), self.cams)

    def test_one_name(self):
        self.assertEqual([c["name"] for c in self.pick(self.cams, "kitchen")], ["kitchen"])

    def test_list_keeps_given_order(self):
        got = self.pick(self.cams, ["bedroom", "living"])
        self.assertEqual([c["name"] for c in got], ["bedroom", "living"])

    def test_missing_name_lists_the_real_ones(self):
        with self.assertRaises(ValueError) as e:
            self.pick(self.cams, ["living", "garden"])
        self.assertIn("garden", str(e.exception))
        self.assertIn("bedroom", str(e.exception))


class SunTurn(unittest.TestCase):
    def setUp(self):
        self.turn = load()["sun_turn"]

    def travel(self, turn, tilt=math.radians(-48)):
        """Where the sun's light heads after the same turns Blender applies."""
        y, z = math.sin(tilt), -math.cos(tilt)
        return (-y * math.sin(turn), y * math.cos(turn), z)

    def test_light_goes_in_through_any_window(self):
        for ix, iy in ((0, -1), (0, 1), (1, 0), (-1, 0)):
            dx, dy, dz = self.travel(self.turn(ix, iy))
            self.assertGreater(dx * ix + dy * iy, 0.5, (ix, iy))
            self.assertLess(dz, 0)

    def test_north_window_keeps_the_old_angle(self):
        self.assertAlmostEqual(self.turn(0, -1), math.radians(28))


if __name__ == "__main__":
    unittest.main()
