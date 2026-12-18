# redeclipse-agents

[Claude Code](https://claude.com/claude-code) agent skills for working on
[Red Eclipse](https://github.com/redeclipse/base).

| Command&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; | What it does |
|---|---|
| `/mapmodel` | Builds, rigs, animates and compiles mapmodels for Red Eclipse, or adds animation to models that already ship. |
| `/vanity` | Builds, fits and animates vanities (hats, glasses, backpacks and other items players wear) for `data/vanities`, with every per-head and per-body variant the engine looks up. |
| `/preview` | Renders models in the engine: menu-style thumbnails with no map in a few seconds, or in-game shots on a lit test map. `/mapmodel` and `/vanity` use it too. |

| | | | |
|:-:|:-:|:-:|:-:|
| ![Clawd walking](examples/clawd/ingame_walk.gif) | ![Vent fan spinning](examples/ventfan/ingame_spin.gif) | ![Blast door opening and closing](examples/blastdoor/ingame_cycle.gif) | ![Alien egg breathing](examples/alien_egg/ingame_breathe.gif) |
| Clawd | Vent fan | Blast door | Alien egg |

## Install

Link (or copy) `.claude` into the root of your [redeclipse/base](https://github.com/redeclipse/base) clone (next to `src/` and `data/`),
and start Claude Code from there:

```bash
git clone https://github.com/Jigoku/redeclipse-agents.git
ln -s "$PWD/redeclipse-agents/.claude" /path/to/redeclipse-base/.claude   # updates with git pull
# or: cp -r redeclipse-agents/.claude /path/to/redeclipse-base/          # copy again to update
```

`redeclipse-base` already gitignores `.claude/`.

## Requirements

- **Blender** 3.6 or newer (tested with 5.0 from Ubuntu's apt and 5.3 from blender.org), on your
  `PATH` as `blender`. A distro build (`apt install blender`) runs on the system Python, so Pillow
  works inside Blender too. The snap and the blender.org tarballs bundle their own Python without
  it, which the skills work around.
- **iqm compiler** ([lsalzman/iqm](https://github.com/lsalzman/iqm)). The skills use an installed
  one (`iqm` on your `PATH`, or `~/.local/bin/iqm`). If there's none, they build it in the scratch
  folder, which needs `git`, `make` and a C++ compiler, and ask before installing it to
  `~/.local/bin` for later sessions.
- **Python 3**, with Pillow for the previews.
- **A built client** (`src/redeclipse_linux`), for `/preview` and the in-engine checks. A game
  window opens for a few seconds while they run. A client built with Steam or Discord finds their
  libraries in `bin/<arch>`, as `redeclipse.sh` arranges.

Every image the skills want you to see comes as a link in the reply, so you can open it from the
chat.

## Using `/mapmodel`

Describe the model. The skill infers or asks about behaviour, size, mounting and which
`data/<pack>` it goes in. Claude Code also picks the skill on its own when you ask for a mapmodel
in plain words.

```
/mapmodel an animated claude code mascot
/mapmodel a spinning fan blade trap for a vent, 32 units across
/mapmodel a sliding blast door that opens when triggered
/mapmodel add a breathing animation to misc/alien_egg
```

What it does:

1. **Plans** first: it writes what it will build (behaviour, size, mounting, parts, anims,
   textures, files) to a `PLAN.md` in its scratch folder, then goes on to build it, so you
   review the plan and its Blender preview together.
2. **Builds** the model in headless Blender at true world size (a player is 20.4 units tall).
3. **Rigs and animates** each part on its own bone, at its real pivot.
4. **Previews** a contact sheet of every animation, with a player-sized figure for scale, and
   waits for you to approve it and the plan before anything goes into `data/` or the game.
5. **Compiles** to `.iqm` and writes `iqm.cfg`, reusing textures from `data/` and binding the
   engine anims (`mapmodel`, `trigger on`, `trigger off`, `walk forward`).
6. **Checks** the config, then renders the model in the engine.
7. **Reports** paths, sizes, pivots, timings, collision and how to add it to a map.

For an existing model, the skill first checks which maps use it and asks how the change should
apply. OBJ models are converted to IQM without moving a vertex, keeping detail levels, collision
meshes and config settings.

Each `data/<pack>` is a separate git submodule. The skill leaves new files uncommitted, and asks
before it creates a branch, commits or pushes.

<details>
<summary><b>Bundled scripts</b> (usable on their own; each prints its options with <code>-h</code>)</summary>

In `.claude/skills/mapmodel/scripts/`:
- **`export_iqe.py`**: imported inside Blender. Exports meshes, armature and actions to `.iqe`, one
  mesh per material, and has `set_linear()` for constant-speed loops.
- **`render_preview.py`**: a Blender contact sheet of every anim, with a player-sized figure.
  `--close` frames a small model (a vanity) alone, from four sides.
- **`check_cfg.py`**: checks an `iqm.cfg` and its LODs as the engine reads them. A missing texture
  fails silently in game, so this is the place it shows up.

</details>

## Using `/vanity`

```
/vanity a glowing halo above the head, gold in FFA and team coloured in team games
/vanity a backpack jetpack for the Back zone
/vanity the crown clips through the trooper head, fix it
/vanity which vanities are missing variants?
```

What it does:

1. **Plans** first, in a `PLAN.md`: zone, tag, which heads and bodies it fits, colours
   (including the wearer's pattern) and anims.
2. **Designs** the model on its own, at true size, with its textures and LODs, and previews it
   (`render_preview.py --close`). Then it waits for you to **approve the design** before it works
   out where it goes.
3. **Places** it: reads the tags on the posed player (`player_tags.py`) and puts the approved
   model on the real body and head in Blender, then writes every folder the engine resolves from
   the item's style and cond (one per head, body or privilege, plus `proj/` for the copy thrown
   off on a headshot), and the `mkvanity` line.
4. **Fits** each variant on its body and head (`vanity_fit.py`), idle and in motion, so clipping
   shows before the game runs. For an item lying on the skin, it measures how far the body slides
   under it in each weapon pose (`tag_drift.py`): the menu's idle pose hides that. Variants share
   one mesh and differ only in their cfg's `mdltrans`, `mdlyaw`, `mdlpitch` and `mdlroll`
   (`variant_offsets.py` works them out from a fitted placement). Then it waits
   for you to **approve the placement** before anything goes into `data/vanities` or the game.
5. **Checks** that every folder the engine looks up exists and that every texture resolves
   (`check_vanity.py`). A missing vanity draws nothing, with no error.
6. **Renders** the player wearing it through the game's own player preview (`vanity_shots.py`),
   in free-for-all and on each team when it takes the team colour, and with a few patterns
   (`mixer=`) when it inherits the wearer's.
7. **Sets the menu thumbnail**, drawn as the vanity menu draws it (`vanity_thumbs.py`), beside
   shipped items of the same zone.

It reuses `/mapmodel`'s exporter and config checker and `/preview`'s engine scripts, so install all three. `data/vanities` is a git
submodule. The skill leaves new files uncommitted and asks before committing.

## Using `/preview`

```
/preview misc/butterfly playing its mapmodel anim, and the robot worker
/preview the halo's lod1 next to the full mesh
/preview the blast door opening and closing, in game
```

Two scripts, in `.claude/skills/preview/scripts/`:
- **`model_thumbs.py`** draws each model with `uimodelpreview`, the widget the menus use, framed on its
  own bounds, and writes one image each (PNG, or GIF for an anim) plus a captioned grid. No map loads,
  so a run takes seconds. It never shows a LOD unless you name the LOD's folder, because previews
  don't switch LODs.
- **`ingame_shots.py`** places the models on an empty, lit map and frames each one, for world scale,
  lighting, textures and trigger timing. A GIF can chain anims (`anim=trigger on+trigger off,gif`).
  A run takes about 15 s.

## Examples

Each example includes its build script, compiled model, `iqm.cfg` and preview sheet.

- [`examples/clawd`](examples/clawd): an animated Claude Code mascot.
- [`examples/ventfan`](examples/ventfan): a 32-unit spinning vent fan trap, textured with existing `dc` metals.
- [`examples/blastdoor`](examples/blastdoor): a sliding blast door that opens when triggered, with collision timed to the trigger.
- [`examples/halo`](examples/halo): a glowing halo vanity above the head, gold in free-for-all and tinted by the team colour in team games.
- [`examples/alien_egg`](examples/alien_egg): a breathing animation added to the shipped `misc/alien_egg`, converted from OBJ with its detail levels and collision mesh intact.

<details>
<summary>Command used to render the images above</summary>

```bash
python3 .claude/skills/preview/scripts/ingame_shots.py shots -p staged \
  "misc/clawd" "misc/clawd:anim=walk forward,gif,view=62/14,label=clawd_walk" "test/ventfan:view=40/50" \
  "test/blastdoor:anim=trigger off,label=blastdoor_closed,view=25/8" \
  "test/blastdoor:anim=trigger on,label=blastdoor_open,view=25/8" "misc/alien_egg:gif" \
  "test/ventfan:gif,view=40/50,label=ventfan_spin" \
  "test/blastdoor:anim=trigger on+trigger off,gif,view=25/8,label=blastdoor_cycle"
```

</details>

## Adding skills

Each skill is a folder under `.claude/skills/<name>/` with a `SKILL.md`. The folder name becomes
the `/<name>` command. Pull requests are welcome.

## License

Everything is zlib ([LICENSE](LICENSE)) except the models, textures and images in `examples/`,
which are [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). `examples/alien_egg`
is adapted from a CC BY 4.0 asset and credits the original author in its README.
