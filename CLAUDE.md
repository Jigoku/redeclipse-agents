# redeclipse-agents

Claude Code skills for Red Eclipse, in `.claude/skills/`. They run from a redeclipse-base clone:
`~/devel/redeclipse-base/.claude` is a symlink to this repo's `.claude`, so edits here are live there.

## Working rules
- Before changing anything, write the plan to an untracked `PLAN.md` here (gitignored) and wait
  for the user to review it.
- Ask before creating a branch, committing or pushing, here, in base or in a `data/` submodule.

## Skills
- `/preview` is the shared base: the engine launcher (`engine_preview.py`), menu thumbnails,
  in-game shots and the IQM reader (`iqmlib.py`). `/mapmodel` and `/vanity` import from it, and
  `/vanity` also uses `/mapmodel`'s exporter and checker. Nothing imports from `/vanity`.
- Check every engine claim against `~/devel/redeclipse-base/src` and `config/`, and name the source
  (`file`, function) in the skill.
- Keep SKILL.md to the workflow and the mistakes that fail silently. Material only some tasks need
  goes in `reference/*.md`, linked from SKILL.md. Script options live in each script's docstring
  (printed by `-h`), not repeated in SKILL.md.
- Scripts print problems and a short summary. Routine passes print only with `-v`.

## Testing a change
Run from `~/devel/redeclipse-base` (scripts there find `src/` and `data/` through the symlink),
with the examples staged under a scratch folder (`<scratch>/staged/test/<name>`, and the halo at
`<scratch>/staged/vanities/halo` with its `mkvanity` line appended to a copy of
`data/vanities/package.cfg`): `check_cfg.py` on each example, `check_vanity.py halo`, a
`vanity_fit.py` sheet, a `model_thumbs.py` grid and an `ingame_shots.py` still and GIF. Compare
with the output from before the change, and view the images.
