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

    def test_scale_bar_is_inside_the_picture(self):
        w, h = self.img.size
        self.assertGreater(light_share(self.img, (10, h - 44, 130, h - 16)), 0.5)


if __name__ == "__main__":
    unittest.main()
