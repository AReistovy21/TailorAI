# Source

nextlevelbuilder/ui-ux-pro-max-skill, commit 6ae86f6, folder `.claude/skills/ui-ux-pro-max`, MIT (see LICENSE).

Copied: SKILL.md, data/, references/, and the four scripts `search.py` needs (search, core, design_system, reasoning_contract). Left out: the script tests and `validate_data.py`.

Changed: in SKILL.md, `${CLAUDE_PLUGIN_ROOT}/.claude/skills/ui-ux-pro-max/` became `.agents/skills/ui-ux-pro-max/`.

The View writer (Gemini) has no shell: the factory runner runs `search.py --design-system` for each View and gives the result to Gemini as `.agents/ui-ux.md`.
