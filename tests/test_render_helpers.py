import ast
import contextlib
import datetime
import io
import math
import unittest
from pathlib import Path

DOC = (Path(__file__).resolve().parent.parent / "plugins" / "shiba-home-studio" / "skills"
       / "blender-interior-render" / "references" / "code" / "render-room.md")
WANTED = {"DEFAULT_SIZE", "NOT_SOLID", "TALL", "CAMERA_GAP", "VIEW_GAP", "VIEW_STEPS", "inside_room",
          "footprint", "camera_spot", "pick_cameras", "sun_turn", "sun_window", "file_word", "auto_cameras", "touches",
          "gaps", "hob_place", "behind", "wall_near", "bare_wall", "room_side", "door_leaf", "wall_gap", "covered",
          "HALLS", "WIDE_DOOR", "is_hall", "shown", "BRIGHT", "COMPASS", "number", "read_site", "sun_position", "expose"}


def load(names=WANTED):
    """Take plain helpers out of the render tool's code block without loading Blender."""
    code = DOC.read_text(encoding="utf-8").split("```python\n", 1)[1].split("\n```", 1)[0]
    keep = []
    for n in ast.parse(code).body:
        if isinstance(n, ast.FunctionDef) and n.name in names:
            keep.append(n)
        elif isinstance(n, ast.Assign) and any(getattr(t, "id", None) in names for t in n.targets):
            keep.append(n)
    space = {"math": math, "datetime": datetime}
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

    def test_l_shaped_room_keeps_camera_inside(self):
        room = [[0, 0], [5, 0], [5, 2], [3, 2], [3, 4], [0, 4]]
        wardrobe = {"type": "wardrobe", "at": [0.35, 3.0], "w": 1.6, "d": 0.6, "facing": "E"}
        (fx, fy), (lx, ly) = self.h["camera_spot"](room, [wardrobe])
        self.assertTrue(self.h["inside_room"](room, fx, fy))
        self.assertTrue(self.h["inside_room"](room, lx, ly))

    def test_furniture_is_matched_by_position_not_label(self):
        wardrobe = {"type": "wardrobe", "at": [6.58, 2.6], "w": 1.6, "d": 0.6, "facing": "E", "room": "Bedroom"}
        plan = {"rooms": [{"name": "Main bedroom", "polygon": BEDROOM}], "furniture": [wardrobe]}
        cam = self.h["auto_cameras"](plan)[0]
        self.assertFalse(self.blocked((cam["from"][:2], cam["look"][:2]), wardrobe))

    def test_full_l_shaped_room_falls_back_inside(self):
        room = [[0, 0], [5, 0], [5, 4], [2, 4], [2, 2], [0, 2]]
        full = [{"type": "wardrobe", "at": [x + 0.5, y + 0.5], "w": 1.0, "d": 1.0} for x in range(5) for y in range(4)]
        (fx, fy), _ = self.h["camera_spot"](room, full)
        self.assertTrue(self.h["inside_room"](room, fx, fy))

    def test_piece_across_a_shared_wall_counts_for_both_rooms(self):
        wardrobe = {"type": "wardrobe", "at": [4.0, 0.5], "w": 1.0, "d": 0.6}
        for room in ([[0, 0], [4, 0], [4, 3], [0, 3]], [[4, 0], [8, 0], [8, 3], [4, 3]]):
            self.assertTrue(self.h["touches"](room, wardrobe), room)
        self.assertFalse(self.h["touches"]([[0, 5], [4, 5], [4, 8], [0, 8]], wardrobe))

    def test_piece_flush_with_a_wall_stays_in_its_room(self):
        wardrobe = {"type": "wardrobe", "at": [3.7, 1.5], "w": 0.6, "d": 2.0}
        self.assertTrue(self.h["touches"]([[0, 0], [4, 0], [4, 3], [0, 3]], wardrobe))
        self.assertFalse(self.h["touches"]([[4, 0], [8, 0], [8, 3], [4, 3]], wardrobe))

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

    def test_empty_list_is_refused(self):
        with self.assertRaises(ValueError):
            self.pick(self.cams, [])

    def test_repeated_name_renders_once(self):
        self.assertEqual([c["name"] for c in self.pick(self.cams, ["living", "living"])], ["living"])

    def test_missing_name_lists_the_real_ones(self):
        with self.assertRaises(ValueError) as e:
            self.pick(self.cams, ["living", "garden"])
        self.assertIn("garden", str(e.exception))
        self.assertIn("bedroom", str(e.exception))


class SunTurn(unittest.TestCase):
    def setUp(self):
        self.h = load()
        self.turn = self.h["sun_turn"]

    def travel(self, turn, tilt=math.radians(-48)):
        """Where the sun's light heads after the same turns Blender applies."""
        y, z = math.sin(tilt), -math.cos(tilt)
        return (-y * math.sin(turn), y * math.cos(turn), z)

    def test_light_goes_in_through_any_window(self):
        for ix, iy in ((0, -1), (0, 1), (1, 0), (-1, 0)):
            dx, dy, dz = self.travel(self.turn(ix, iy))
            self.assertGreater(dx * ix + dy * iy, 0.5, (ix, iy))
            self.assertLess(dz, 0)

    def test_sun_uses_the_biggest_window(self):
        small, big = ("a", "in", 0, 1.0, 1.2), ("b", "in", 0, 2.4, 1.5)
        self.assertEqual(self.h["sun_window"]([small, big])[0], "b")
        self.assertIsNone(self.h["sun_window"]([]))

    def test_north_window_keeps_the_old_angle(self):
        self.assertAlmostEqual(self.turn(0, -1), math.radians(28))


def two_rooms(**door):
    """A bedroom to the left of a hall, with a door in the wall between them."""
    door = {"kind": "door", "at": 1.0, "width": 0.9, **door}
    return {
        "walls": [{"from": a, "to": b, "openings": o} for a, b, o in (
            ([0, 0], [6, 0], []), ([6, 0], [6, 3], []), ([6, 3], [0, 3], []), ([0, 3], [0, 0], []),
            ([4, 0], [4, 3], [door]))],
        "rooms": [{"name": "Bedroom", "polygon": [[0, 0], [4, 0], [4, 3], [0, 3]]},
                  {"name": "Hall", "polygon": [[4, 0], [6, 0], [6, 3], [4, 3]]}],
        "furniture": []}


class Doors(unittest.TestCase):
    def setUp(self):
        self.h = load()

    def leaf(self, plan):
        wall = plan["walls"][4]
        return self.h["door_leaf"](plan, wall, wall["openings"][0])

    def test_opens_into_the_room_and_not_the_hall(self):
        hinge, edge = self.leaf(two_rooms())
        self.assertLess(edge[0], 4)
        self.assertAlmostEqual(hinge[1], edge[1])  # open at a right angle to its wall

    def test_the_plan_can_say_which_room_and_hinge(self):
        for name, sign in (("Hall", 1), ("Bedroom", -1)):
            for hinge, y in (("start", 1.0), ("end", 1.9)):
                got, edge = self.leaf(two_rooms(opens_into=name, hinge=hinge))
                self.assertGreater(sign * (edge[0] - 4), 0.5, (name, hinge))
                self.assertAlmostEqual(got[1], y, delta=0.1)

    def test_furniture_in_the_way_turns_the_door_around(self):
        plan = two_rooms()
        plan["furniture"] = [{"type": "wardrobe", "at": [3.6, 1.5], "w": 0.6, "d": 1.0}]
        self.assertGreater(self.leaf(plan)[1][0], 4)

    def test_blocked_on_both_sides_stays_shut(self):
        plan = two_rooms()
        plan["furniture"] = [{"type": "wardrobe", "at": [x, 1.5], "w": 0.6, "d": 1.0} for x in (3.6, 4.4)]
        self.assertIsNone(self.leaf(plan))

    def test_door_does_not_open_through_a_wall(self):
        # The hall is only 0.7 m deep, so the door has to stand open in the bedroom.
        plan = two_rooms()
        for a, b in ((0, 1), (1, 0), (1, 1), (2, 0)):
            plan["walls"][a]["to" if b else "from"][0] = 4.7
        plan["rooms"][0]["name"], plan["rooms"][1]["name"] = "Hall", "Store"
        self.assertLess(self.leaf(plan)[1][0], 4)
        plan["walls"][4]["openings"][0]["opens_into"] = "Store"
        self.assertIsNone(self.leaf(plan))

    def test_wide_door_is_not_drawn_as_one_open_leaf(self):
        self.assertIsNone(self.leaf(two_rooms(width=1.8, at=0.6)))

    def test_hall_words(self):
        for name, hall in (("Entrance hall", True), ("Hallway", True), ("Entry", True), ("Centre room", False), ("Entertainment", False)):
            self.assertEqual(self.h["is_hall"](name), hall, name)

    def test_hidden_layers_do_not_block_a_door(self):
        plan = two_rooms()
        plan["furniture"] = [{"type": "wardrobe", "at": [x, 1.5], "w": 0.6, "d": 1.0, "layer": n} for x, n in ((3.6, "A"), (4.4, "B"))]
        self.assertIsNone(self.leaf(self.h["shown"](plan)))
        self.assertIsNotNone(self.leaf(self.h["shown"](plan, ["A", "B"])))

    def test_rug_does_not_block_a_door(self):
        plan = two_rooms(opens_into="Bedroom")
        plan["furniture"] = [{"type": "rug", "at": [3.5, 1.5], "w": 1.0, "d": 2.0}]
        self.assertIsNotNone(self.leaf(plan))


class Kitchen(unittest.TestCase):
    def setUp(self):
        self.h = load()

    def test_gaps_leave_out_holes_and_slivers(self):
        got = self.h["gaps"](0.0, 3.0, [(1.0, 1.5), (1.4, 2.0), (2.99, 3.5)])
        self.assertEqual(got, [(0.0, 1.0), (2.0, 2.99)])
        self.assertEqual(self.h["gaps"](0.0, 1.0, [(-1.0, 2.0)]), [])

    def test_hob_keeps_clear_of_the_window(self):
        window = (0.1, 1.4, 1.0, 2.1)
        hob, sink, hood = self.h["hob_place"](3.0, [window])
        self.assertLess(hob + 0.3, window[0])
        self.assertGreater(sink, window[0])
        self.assertTrue(hood)

    def test_window_along_the_whole_counter_means_no_hood(self):
        self.assertFalse(self.h["hob_place"](3.0, [(-1.5, 1.5, 1.0, 2.1)])[2])

    def test_short_counter_has_only_a_sink(self):
        self.assertIsNone(self.h["hob_place"](1.0, [])[0])

    def test_window_behind_is_found_from_every_side(self):
        # A room of 4 by 4 with a window off centre in each wall, and a counter against each.
        ends = [[0, 0], [4, 0], [4, 4], [0, 4], [0, 0]]
        walls = [{"from": a, "to": b, "openings": [{"kind": "window", "at": 0.5, "width": 1.0, "sill": 1.1, "head": 2.0}]}
                 for a, b in zip(ends, ends[1:])]
        turns = (0.0, -math.pi / 2, math.pi, math.pi / 2)  # facing S, W, N and E
        for (x, y), turn in zip(((2, 0.4), (3.6, 2), (2, 3.6), (0.4, 2)), turns):
            found = self.h["behind"]({"walls": walls}, x, y, turn, 0.6)
            self.assertEqual(len(found), 1, (x, y))
            x0, x1, sill, head = found[0]
            self.assertAlmostEqual(x1 - x0, 1.0)
            self.assertAlmostEqual(abs(x0 + x1) / 2, 1.0)
            self.assertEqual((sill, head), (1.1, 2.0))


class Walls(unittest.TestCase):
    def setUp(self):
        self.h = load()

    def test_panel_stops_at_an_opening_and_a_corner(self):
        plan = {"walls": [{"from": [0, 0], "to": [5, 0], "openings": [{"kind": "door", "at": 3.5, "width": 0.9}]},
                          {"from": [0, 0], "to": [0, 4]}, {"from": [5, 0], "to": [5, 4]}]}
        lo, hi = self.h["bare_wall"](plan, 2.0, 0.3, 0.0, 0.4)
        self.assertAlmostEqual(lo, -1.92, delta=0.05)
        self.assertAlmostEqual(hi, 1.5, delta=0.05)

    def test_no_panel_over_a_window_right_behind(self):
        wall = {"from": [0, 0], "to": [5, 0], "openings": [{"kind": "window", "at": 1.7, "width": 1.6}]}
        lo, hi = self.h["bare_wall"]({"walls": [wall]}, 2.5, 0.3, 0.0, 0.4)
        self.assertLess(hi - lo, 0.1)

    def test_piece_a_little_off_the_wall_still_counts(self):
        plan = {"walls": [{"from": [0, 0], "to": [5, 0], "openings": [{"kind": "door", "at": 3.5, "width": 0.9}]}]}
        for y in (0.3, 0.4, 0.5):
            self.assertAlmostEqual(self.h["bare_wall"](plan, 2.0, y, 0.0, 0.4)[1], 1.5, delta=0.05)

    def test_wall_with_no_length_is_left_out(self):
        plan = self.h["shown"]({"walls": [{"from": [1, 1], "to": [1, 1]}, {"from": [0, 0], "to": [5, 0]}]})
        self.assertEqual(len(plan["walls"]), 1)

    def test_piece_standing_free_is_not_limited(self):
        lo, hi = self.h["bare_wall"]({"walls": [{"from": [0, 0], "to": [5, 0]}]}, 2.0, 3.0, 0.0, 0.4)
        self.assertEqual((lo, hi), (-3.0, 3.0))

    def area(self, outline, rooms=()):
        plan = {"walls": [{"from": a, "to": b} for a, b in zip(outline, outline[1:])],
                "rooms": [{"polygon": r} for r in rooms]}
        strips = self.h["covered"](plan)
        return strips, sum((x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in strips)

    def test_ceiling_leaves_out_the_notch_of_an_l_shape(self):
        shape = [[0, 0], [6, 0], [6, 3], [3, 3], [3, 6], [0, 6], [0, 0]]
        strips, total = self.area(shape)
        self.assertAlmostEqual(total, 27, delta=3)
        self.assertFalse(any(x0 < 5 < x1 and y0 < 5 < y1 for x0, y0, x1, y1 in strips))

    def test_open_walls_fall_back_to_the_rooms(self):
        _, total = self.area([[0, 0], [4, 0], [4, 3]], [[[0, 0], [4, 0], [4, 3], [0, 3]]])
        self.assertAlmostEqual(total, 12, delta=2)


NAIROBI = {"top_faces": "N", "latitude": -1.29, "longitude": 36.82, "utc_hours": 3, "date": "2026-06-21", "time": "09:30"}


class Site(unittest.TestCase):
    def setUp(self):
        self.h = load()

    def read(self, **changes):
        site = {k: v for k, v in {**NAIROBI, **changes}.items() if v is not None}
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            return self.h["read_site"]({"site": site}), said.getvalue()

    def sun(self, **changes):
        return self.h["sun_position"](self.read(**changes)[0])

    def test_plan_without_a_site_is_quiet(self):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            self.assertIsNone(self.h["read_site"]({}))
        self.assertEqual(said.getvalue(), "")

    def test_missing_north_or_latitude_falls_back_and_says_so(self):
        for gone, word in (("top_faces", "top"), ("latitude", "latitude")):
            site, said = self.read(**{gone: None})
            self.assertIsNone(site)
            self.assertIn(word, said)

    def test_zero_is_a_real_value(self):
        self.assertEqual(self.read(top_faces=0, latitude=0)[0]["latitude"], 0)

    def test_the_rest_has_defaults(self):
        site, said = self.read(longitude=None, utc_hours=None, date=None, time=None)
        self.assertEqual((site["floor"], said), (1, ""))
        up, bearing = self.h["sun_position"](site)
        self.assertGreater(up, 30)
        self.assertTrue(60 < bearing < 120)  # morning sun in the east

    def test_direction_as_word_or_degrees(self):
        self.assertEqual(self.read(top_faces="sw")[0]["top_faces"], self.read(top_faces=225)[0]["top_faces"])
        with self.assertRaises(ValueError):
            self.read(top_faces="up")

    def test_numbers_may_be_text_and_bad_ones_are_explained(self):
        site, _ = self.read(top_faces="225", floor="5", latitude="1")
        self.assertEqual((site["top_faces"], site["floor"], site["latitude"]), (225, 5, 1))
        with self.assertRaises(ValueError) as e:
            self.read(latitude="north")
        self.assertIn("latitude", str(e.exception))
        with self.assertRaises(ValueError):
            self.h["read_site"]({"site": "top of the plan faces north"})

    def test_bad_date_or_time_is_explained(self):
        for bad in ({"date": "June"}, {"time": "25:00"}, {"time": 10}):
            with self.assertRaises(ValueError) as e:
                self.read(**bad)
            self.assertIn("date", str(e.exception))

    def test_sun_matches_known_positions(self):
        # Noon height is 90 minus latitude plus the sun's tilt. London time is close to sun time.
        london = {"latitude": 51.5, "longitude": 0, "utc_hours": 0, "time": "12:00"}
        for date, height in (("2026-06-21", 61.9), ("2026-12-21", 15.1), ("2026-03-21", 38.7)):
            up, bearing = self.sun(date=date, **london)
            self.assertAlmostEqual(up, height, delta=0.7)
            self.assertAlmostEqual(bearing, 180, delta=4)

    def test_sun_is_in_the_north_at_noon_south_of_the_equator(self):
        _, bearing = self.sun(latitude=-33.9, longitude=151.2, utc_hours=10, time="12:00")
        self.assertLess(min(bearing, 360 - bearing), 5)

    def test_sun_moves_from_east_to_west_and_sets(self):
        self.assertTrue(45 < self.sun(time="09:30")[1] < 90)
        self.assertTrue(270 < self.sun(time="17:00")[1] < 315)
        self.assertLess(self.sun(time="22:00")[0], 0)


class Exposure(unittest.TestCase):
    def setUp(self):
        self.expose = load()["expose"]

    def test_darker_picture_gets_more_exposure(self):
        stops = [self.expose([[v] * 3] * 100)[1] for v in (0.4, 0.2, 0.1)]
        self.assertAlmostEqual(stops[1] - stops[0], 1, places=3)
        self.assertAlmostEqual(stops[2] - stops[1], 1, places=3)

    def test_bright_window_does_not_darken_the_room(self):
        room = [[0.2] * 3] * 90
        self.assertAlmostEqual(self.expose(room)[1], self.expose(room + [[50.0] * 3] * 10)[1], places=2)

    def test_warm_cast_is_reduced_but_not_removed(self):
        gain, _ = self.expose([[0.4, 0.3, 0.2]] * 100)
        self.assertLess(gain[0], 1)
        self.assertGreater(gain[2], 1)
        self.assertGreater(0.4 * gain[0], 0.2 * gain[2])

    def test_black_picture_does_not_fail(self):
        self.assertTrue(math.isfinite(self.expose([[0, 0, 0]] * 4)[1]))


if __name__ == "__main__":
    unittest.main()
