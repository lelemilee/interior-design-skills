"""Word check for the plugin folder, modelled on the Claude directory policy.

Run it with Python: it scans every file under plugins/shiba-home-studio (or
the folder given as the first argument), code blocks included, and prints
each match. Binary files other than the plugin icon count as matches.
No output after the summary line means the folder is clean.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "plugins" / "shiba-home-studio"
CHECKS = {
    "web address": r"https?:|www\.|\b[\w-]+\.(?:com|net|org|io|dev|app|top|ai|me|sh|co|cdn)\b",
    "install or download": r"\b(?:install\w*|uninstall\w*|download\w*|setup\w*|set up|package\w*|requirements\.txt|pyproject)\b",
    "package manager": r"\b(?:pip3?|pipx|npm|npx|yarn|pnpm|conda|mamba|brew|apt(?:-get)?|winget|choco|scoop|cargo|gem|poetry|package manager)\b|uv",
    "shell command": r"\b(?:bash|zsh|powershell|cmd\.exe|sudo|chmod|curl|wget|subprocess|os\.system|popen|shell|terminal|command line)\b|#!|&&|\bexec\(|\beval\(",
    "variable or placeholder": r"\$|%[^%\n]*%|\{\{|\$\{|user_config|\benviron\b|getenv|process\.env",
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
# Prose outside code blocks should read as plain sentences, not code.
PROSE = {
    "code-style assignment": r"[\w`'\")\]]\s*=(?!=)",
    "name in capitals with underscores": r"(?<![A-Za-z0-9])_*[A-Z][A-Z0-9]*_[A-Z0-9_]*",
}
CASE_SENSITIVE = ("hook name", "name in capitals with underscores")
# The one line plugin.json needs to point the directory at the plugin icon.
ICON_LINE = r'^\s*"icon":\s*"\./\.claude-plugin/[\w-]+\.png",?\s*$'


def scan_text(text, markdown, manifest=False):
    """Return (line number, check name, matched text) for every hit in text.

    In the plugin manifest the icon line is allowed, and nothing else.
    """
    found = []
    fenced = False
    for n, line in enumerate(text.splitlines(), 1):
        if manifest and re.match(ICON_LINE, line):
            continue
        if line.startswith("```"):
            fenced = not fenced
        checks = dict(CHECKS, **(PROSE if markdown and not fenced else {}))
        for name, pattern in checks.items():
            for m in re.finditer(pattern, line, 0 if name in CASE_SENSITIVE else re.I):
                found.append((n, name, m.group(0)))
    return found


def main():
    hits = 0
    root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT
    files = sorted(p for p in root.rglob("*") if p.is_file())
    for path in files:
        data = path.read_bytes()
        if path.parent.name == ".claude-plugin" and path.suffix == ".png":
            continue  # the plugin icon, the one picture the directory allows
        if b"\0" in data:
            hits += 1
            print(path.relative_to(root), "binary file")
            continue
        manifest = path.name == "plugin.json" and path.parent.name == ".claude-plugin"
        for n, name, text in scan_text(data.decode("utf-8"), path.suffix == ".md", manifest):
            hits += 1
            print(path.relative_to(root), n, name, repr(text))
    print("checked", len(files), "files:", hits, "matches")
    sys.exit(1 if hits else 0)


if __name__ == "__main__":
    main()
