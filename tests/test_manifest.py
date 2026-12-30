import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "shiba-home-studio" / ".claude-plugin" / "plugin.json"
MARKET = ROOT / ".claude-plugin" / "marketplace.json"

# What the live directory listing has. An update that changes any of these
# is refused, so change them here only after Anthropic accepts the change.
LIVE = {"name": "shiba-home-studio", "displayName": "Shiba Home Studio", "author": {"name": "lelemilee"}}


class Manifest(unittest.TestCase):
    def setUp(self):
        self.plugin = json.loads(PLUGIN.read_text())
        self.market = json.loads(MARKET.read_text())

    def test_matches_live_listing(self):
        for key, value in LIVE.items():
            self.assertEqual(self.plugin.get(key), value, key)

    def test_versions_match(self):
        version = self.plugin["version"]
        self.assertEqual(self.market["metadata"]["version"], version)
        entry = [p for p in self.market["plugins"] if p["name"] == LIVE["name"]]
        self.assertEqual(len(entry), 1)
        self.assertEqual(entry[0]["version"], version)


if __name__ == "__main__":
    unittest.main()
