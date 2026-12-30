"""Word check for the plugin folder, modelled on the Claude directory policy.

Run from the repo root with Python: it scans every file under
plugins/shiba-home-studio, code blocks included, and prints each match.
No output after the summary line means the folder is clean.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "plugins" / "shiba-home-studio"
CHECKS = {
    "web address": r"https?:|www\.|\b[\w-]+\.(?:com|net|org|io|dev|app|top|ai|me|sh|co|cdn)\b",
    "install or download": r"\b(?:install\w*|uninstall\w*|download\w*|setup\.py|requirements\.txt|pyproject)\b",
    "package manager": r"\b(?:pip3?|pipx|npm|npx|yarn|pnpm|conda|mamba|brew|apt(?:-get)?|winget|choco|scoop|cargo|gem|uv|poetry|package manager)\b",
    "shell command": r"\b(?:bash|zsh|powershell|cmd\.exe|sudo|chmod|curl|wget|subprocess|os\.system|popen|shell|terminal|command line)\b|#!|&&|\bexec\(|\beval\(",
    "variable or placeholder": r"\$|%[A-Za-z_]+%|\{\{|\$\{|user_config|\benviron\b|getenv|process\.env",
    "character code": r"\\|&#?\w+;|%[0-9A-Fa-f]{2}|\bchr\(|\bord\(",
    "settings or credentials file": r"\.mcp\.json|settings(?:\.local)?\.json|\.claude/|\.env\b|credential|\.npmrc|\.netrc|api[ _-]?key|\btoken\b|password|secret",
    "hook name": r"\b(?:SessionStart|SessionEnd|PreToolUse|PostToolUse|UserPromptSubmit|PreCompact|SubagentStop|Notification)\b",
    "agent file": r"\b(?:CLAUDE|AGENTS|GEMINI)\.md\b|\.cursorrules",
    "command-line option": r"(?:^|[\s`'\"(\[])--[A-Za-z][\w-]*",
    "another agent": r"\b(?:agent|subagent|claude -p|codex|spawn)\b",
    "address-like code": r"\b(?:window|globalThis)\.\w|\b(?:self|parent|top)\.(?:top|parent|location|opener|frames|document)\b|\blocation\.\w|document\.(?:location|domain|cookie)",
    "picture or font file": r"\.(?:png|jpe?g|gif|svg|webp|ico|bmp|ttf|otf|woff2?)\b|\bicon\b",
    "unusual link": r"\[[^\]]*\]\([^)]*\s[^)]*\)|<https?:|\bhref=['\"]https?",
}
# Blender API names that only look like a match: a mesh map attribute (.uv) and a
# vertex position (.co), plus CSS like calc(100% - 24px).
ALLOW = re.compile(r"\.uv\b|\.co\.[xyz]\b|\b\d+% - \d+px")


def main():
    hits = 0
    files = sorted(p for p in ROOT.rglob("*") if p.is_file() and p.suffix in (".md", ".json"))
    for path in files:
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            text = ALLOW.sub("", line)
            for name, pattern in CHECKS.items():
                for m in re.finditer(pattern, text, re.I if name not in ("hook name",) else 0):
                    hits += 1
                    print(path.relative_to(ROOT), n, name, repr(m.group(0)))
    print("checked", len(files), "files:", hits, "matches")
    sys.exit(1 if hits else 0)


if __name__ == "__main__":
    main()
