import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from directory_check import scan_text  # noqa: E402


def names(text, markdown=True):
    return [name for _, name, _ in scan_text(text, markdown)]


class ProseChecks(unittest.TestCase):
    def test_assignment_in_prose(self):
        for line in ("Pass samples=24 first.", "Set size  = (600, 400).", "Use flat =",
                     "Set `samples` = 24.", 'Use options["x"] = 1.'):
            self.assertIn("code-style assignment", names(line), line)

    def test_comparison_is_not_assignment(self):
        self.assertNotIn("code-style assignment", names("Check a == b."))

    def test_capitals_with_underscores(self):
        for line in ("Raise WINDOW_W a little.", "It fills __TITLE__ in."):
            self.assertIn("name in capitals with underscores", names(line), line)

    def test_prose_rules_skip_code_blocks(self):
        text = "Plain words.\n```python\nWINDOW_W = 30.0\n```\nMore words."
        self.assertEqual(names(text), [])

    def test_prose_rules_skip_non_markdown(self):
        self.assertEqual(names("WINDOW_W = 30.0", markdown=False), [])


class WordChecks(unittest.TestCase):
    def test_uv_anywhere(self):
        self.assertIn("package manager", names("```\nme.uv_layers.new()\n```"))

    def test_word_checks_cover_code_blocks(self):
        self.assertIn("install or download", names("```\n# install it\n```"))

    def test_plain_sentence_is_clean(self):
        self.assertEqual(names("Render the living room in two styles."), [])


class IconLine(unittest.TestCase):
    LINE = '  "icon": "./.claude-plugin/icon.png",'

    def test_icon_line_allowed_in_manifest(self):
        self.assertEqual(scan_text(self.LINE, False, manifest=True), [])

    def test_icon_line_flagged_elsewhere(self):
        self.assertIn("picture or font file", [n for _, n, _ in scan_text(self.LINE, False)])

    def test_only_the_icon_line_is_allowed(self):
        text = self.LINE + '\n  "note": "icon.png https://example.com"'
        hits = [n for n, _, _ in scan_text(text, False, manifest=True)]
        self.assertTrue(hits and set(hits) == {2})

    def test_icon_outside_plugin_folder_is_flagged(self):
        self.assertTrue(scan_text('  "icon": "https://example.com/icon.png",', False, manifest=True))


if __name__ == "__main__":
    unittest.main()
