import json
import tempfile
import unittest
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    Image = None

DOC = (Path(__file__).resolve().parent.parent / "plugins" / "shiba-home-studio" / "skills"
       / "floor-plan-to-3d" / "references" / "code" / "overlay-check.md")
PLAN = {"walls": [{"from": [0, 0], "to": [4, 0]}, {"from": [4, 0], "to": [4, 3]},
                  {"from": [4, 3], "to": [0, 3]}, {"from": [0, 3], "to": [0, 0]}],
        "rooms": [{"name": "Living", "polygon": [[0, 0], [4, 0], [4, 3], [0, 3]]}]}


def light_share(img, box):
    px = list(img.crop(box).convert("L").getdata())
    return sum(p > 180 for p in px) / len(px)


@unittest.skipUnless(Image, "needs Pillow")
class OverlayOnDarkPicture(unittest.TestCase):
    def setUp(self):
        code = DOC.read_text(encoding="utf-8").split("```python\n", 1)[1].split("\n```", 1)[0]
        self.space = {}
        exec(compile(code, str(DOC), "exec"), self.space)
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "plan.json").write_text(json.dumps(PLAN), encoding="utf-8")
        # A dark picture whose plan reaches its bottom edge, like a tight scan.
        Image.new("RGB", (400, 300), (10, 10, 10)).save(self.tmp / "pic.png")
        out = self.space["draw"](self.tmp / "plan.json", self.tmp / "out.png",
                                 picture=self.tmp / "pic.png", scale=80, origin=(40, 30))
        self.img = Image.open(out)

    def test_room_name_sits_on_a_light_card(self):
        cx, cy = 40 + 2 * 80, 30 + 1.5 * 80
        self.assertGreater(light_share(self.img, (cx - 30, cy - 14, cx + 30, cy + 10)), 0.5)

    def test_wall_line_stays_visible_under_a_card(self):
        # The left wall at x 0 runs right past the room name's card in a narrow room.
        space, tmp = self.space, self.tmp
        plan = {"walls": [{"from": [0, 0], "to": [0, 3]}, {"from": [1.5, 0], "to": [1.5, 3]}],
                "rooms": [{"name": "Common bathroom", "polygon": [[0, 0], [1.5, 0], [1.5, 3], [0, 3]]}]}
        (tmp / "narrow.json").write_text(json.dumps(plan), encoding="utf-8")
        Image.new("RGB", (300, 400), (10, 10, 10)).save(tmp / "narrow.png")
        img = Image.open(space["draw"](tmp / "narrow.json", tmp / "narrow-out.png",
                                       picture=tmp / "narrow.png", scale=100, origin=(70, 40))).convert("RGB")
        r, g, b = img.getpixel((70, 40 + 150))
        self.assertGreater(r, g + 40)

    def test_scale_bar_is_inside_the_picture(self):
        w, h = self.img.size
        # A spot on the scale card that no wall crosses.
        self.assertGreater(light_share(self.img, (16, h - 20, 30, h - 14)), 0.9)
        # The card ends with the "1 m" text, inside the picture.
        row = [p > 180 for p in self.img.convert("L").crop((0, h - 20, w, h - 19)).getdata()]
        self.assertLess(max(i for i, light in enumerate(row) if light), w - 1)

    def test_clean_plan_keeps_scale_bar_at_high_scale(self):
        img = Image.open(self.space["draw"](self.tmp / "plan.json", self.tmp / "clean.png", scale=300)).convert("L")
        # Down a column through the bar: the top wall, the bottom wall, then the bar.
        dark = [img.getpixel((img.size[0] // 4, y)) < 80 for y in range(img.size[1])]
        runs = sum(1 for y in range(1, len(dark)) if dark[y] and not dark[y - 1])
        self.assertEqual(runs, 3)

if __name__ == "__main__":
    unittest.main()
