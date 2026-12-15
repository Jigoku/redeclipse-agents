# redeclipse-agents

[Claude Code](https://claude.com/claude-code) agent skills for working on
[Red Eclipse](https://github.com/redeclipse/base).

| Command | What it does |
|---|---|
| `/redeclipse-mapmodel` | Builds, rigs, animates and compiles mapmodels for Red Eclipse, or adds animation to models that already ship. |

| | | | |
|:-:|:-:|:-:|:-:|
| ![Clawd walking](examples/clawd/ingame_walk.gif) | ![Vent fan spinning](examples/ventfan/ingame_spin.gif) | ![Blast door opening and closing](examples/blastdoor/ingame_cycle.gif) | ![Alien egg breathing](examples/alien_egg/ingame_breathe.gif) |
| Clawd | Vent fan | Blast door | Alien egg |

## Install

Copy `.claude` into the root of your ([redeclipse/base](https://github.com/redeclipse/base)) clone (next to `src/` and `data/`), and
start Claude Code from there:

```bash
git clone https://github.com/Jigoku/redeclipse-agents.git
cp -r redeclipse-agents/.claude /path/to/redeclipse-base/
```

`redeclipse-base` already gitignores `.claude/`. To update, pull this repo and copy again.

## Requirements

- **Blender** 3.6 or newer (tested with 5.3), on your `PATH` as `blender`.
- **iqm compiler** ([lsalzman/iqm](https://github.com/lsalzman/iqm)). If `iqm` isn't on your
  `PATH`, the skill builds it, which needs `git`, `make` and a C++ compiler.
- **Python 3**, for the config checker.
- **Optional:** a built client (`src/redeclipse_linux`), to test the model in the engine. A game
  window opens for a few seconds.

## Using `/redeclipse-mapmodel`

Describe the model. The skill infers or asks about behaviour, size, mounting and which
`data/<pack>` it goes in. Claude Code also picks the skill on its own when you ask for a mapmodel
in plain words.

```
/redeclipse-mapmodel an animated claude code mascot
/redeclipse-mapmodel a spinning fan blade trap for a vent, 32 units across
/redeclipse-mapmodel a sliding blast door that opens when triggered
/redeclipse-mapmodel add a breathing animation to misc/alien_egg
```

What it does:

1. **Builds** the model in headless Blender at true world size (a player is 20.4 units tall).
2. **Rigs and animates** each part on its own bone, at its real pivot.
3. **Previews** a contact sheet of every animation, with a player-sized figure for scale.
4. **Compiles** to `.iqm` and writes `iqm.cfg`, reusing textures from `data/` and binding the
   engine anims (`mapmodel`, `trigger on`, `trigger off`, `walk forward`).
5. **Checks** the config, then loads the model in the engine.
6. **Reports** paths, sizes, pivots, timings, collision and how to add it to a map.

For an existing model, the skill first checks which maps use it and asks how the change should
apply. OBJ models are converted to IQM without moving a vertex, keeping detail levels, collision
meshes and config settings.

Each `data/<pack>` is a separate git submodule, so commit new models in that pack's repo.

<details>
<summary><b>Bundled scripts</b> (usable on their own)</summary>

All in `.claude/skills/redeclipse-mapmodel/scripts/`.

**`export_iqe.py`**: imported inside Blender. Exports meshes, armature and actions to `.iqe`,
one mesh per material. Includes `set_linear()` for constant-speed loops.

**`render_preview.py`**: renders the contact sheet. `--hide` skips meshes that never render,
such as collision meshes.
```bash
blender --background --python render_preview.py -- model.iqe out.png [--scale 100] [--no-anim] [--hide collide]
```

**`check_cfg.py`**: checks an `iqm.cfg` the way the engine reads it. Missing textures fail
silently in-game, so check here.
```bash
python3 check_cfg.py data/<pack>/<name>
```

**`ingame_shots.py`**: renders stills and GIFs in the real engine, framing each model
automatically. A GIF can chain anims (`anim=trigger on+trigger off,gif`). Needs a built client,
and Pillow for GIFs.
```bash
python3 ingame_shots.py outdir "<pack>/<name>" "<pack>/<name>:anim=mapmodel,gif" [-p staged_dir] [--size 256]
```

</details>

## Examples

Each example includes its build script, compiled model, `iqm.cfg` and preview sheet.

- [`examples/clawd`](examples/clawd): an animated Claude Code mascot.
- [`examples/ventfan`](examples/ventfan): a 32-unit spinning vent fan trap, textured with existing `dc` metals.
- [`examples/blastdoor`](examples/blastdoor): a sliding blast door that opens when triggered, with collision timed to the trigger.
- [`examples/alien_egg`](examples/alien_egg): a breathing animation added to the shipped `misc/alien_egg`, converted from OBJ with its detail levels and collision mesh intact.

<details>
<summary>Command used to render the images above</summary>

```bash
python3 .claude/skills/redeclipse-mapmodel/scripts/ingame_shots.py shots -p staged \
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
