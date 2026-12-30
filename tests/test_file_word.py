import ast
import unittest
from pathlib import Path

DOC = (Path(__file__).resolve().parent.parent / "plugins" / "shiba-home-studio" / "skills"
       / "blender-interior-render" / "references" / "code" / "render-room.md")


def load_file_word():
    """Take file_word out of the render tool's code block without loading Blender."""
    text = DOC.read_text(encoding="utf-8")
    code = text.split("```python\n", 1)[1].split("\n```", 1)[0]
    node = next(n for n in ast.parse(code).body if isinstance(n, ast.FunctionDef) and n.name == "file_word")
    space = {}
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(DOC), "exec"), space)
    return space["file_word"]


class FileWord(unittest.TestCase):
    def setUp(self):
        self.file_word = load_file_word()

    def test_room_name_becomes_file_word(self):
        self.assertEqual(self.file_word("Living / Dining"), "living-dining")

    def test_empty_name_uses_view_number(self):
        self.assertEqual(self.file_word("/", 0), "view1")

    def test_repeated_names_get_numbers(self):
        self.assertEqual(self.file_word("Bed 2", 1, ["bed-2"]), "bed-2-2")
        self.assertEqual(self.file_word("bed-2", 2, ["bed-2", "bed-2-2"]), "bed-2-3")


if __name__ == "__main__":
    unittest.main()
