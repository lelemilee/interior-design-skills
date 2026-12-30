# Plugin directory notes

What got Shiba Home Studio through the Claude plugin directory, for whoever changes the plugin next. Version 1.0.3 passed on Dec 30, 2026, after 1.0.0 to 1.0.2 were refused.

## What the directory checks

- Every file in `plugins/shiba-home-studio`, code blocks included, against a word list it does not publish.
- A refusal names some of the files and a rough reason, not the words. Fixing only the named file is often not enough.
- An update to a live plugin must keep `name`, `displayName` and `author` in `plugin.json` exactly as the live version has them. 1.0.5 was refused on Dec 30, 2026 only because `displayName` changed. To change the shown name, ask Anthropic through Get help on the plugin's portal page rather than pushing it.
- Other publishers' public commit history (Dec 2026) reports that the local plugin validate check passed versions the directory refused, and that updates to a live plugin can be refused again. Treat both as reports, not the directory's own word.

## What worked

- No scripts, hooks or images other than the icon. Tools are Python code blocks in Markdown that Claude saves and runs.
- No install, setup, download or package wording, and no package manager names. `uv` counts, so the render tool uses Blender's generated coordinates instead of UV layers, and icospheres instead of UV spheres.
- No `$`, `%...%`, `${}`, backslash codes, settings file names, command-line flags or web addresses.
- Prose describes options in plain sentences. No `name=value` text, no argument tables of code names, and no capitals-with-underscores names outside code blocks. Exact option names stay in the Python code.
- No string splitting or odd spellings to hide a word. Change the design or the wording instead.

## Before every release

1. Run `python3 scripts/directory_check.py` (it should print 0 matches) and `python3 -m unittest discover -s tests`.
2. Diff the plugin folder against the last version that passed, and keep new text to the same plain wording.
3. Check that `name`, `displayName` and `author` match the live version. `tests/test_manifest.py` holds the live values; change them there only after Anthropic accepts a new name.
4. Bump the version in `plugins/shiba-home-studio/.claude-plugin/plugin.json` and both fields in `.claude-plugin/marketplace.json`.
5. Bundle text changes into one version, since each update is checked again.
