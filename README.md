# redeclipse-agents

[Claude Code](https://claude.com/claude-code) agent skills for working on
[Red Eclipse](https://github.com/redeclipse/base).

| Command | What it does |
|---|---|
| `/redeclipse-mapmodel` | Builds, rigs, animates, previews, compiles and checks mapmodels (props, doors, traps, moving obstacles, static props) as `.iqm` with an `iqm.cfg` |

## Install

Copy `.claude` into the root of your Red Eclipse clone, next to `src/` and `data/`:

```bash
git clone https://github.com/Jigoku/redeclipse-agents.git
cp -r redeclipse-agents/.claude /path/to/redeclipse-base/
```

`redeclipse-base` already gitignores `.claude/`, so the skills won't show up in your commits.
To update, pull this repo and copy again.

Start Claude Code from the root of your `redeclipse-base` clone, so the skill can find `src/`
and `data/`.

## Requirements

- **Blender** 3.6 or newer (tested with 5.3), on your `PATH` as `blender`. The skill runs it headless.
- **iqm compiler** ([lsalzman/iqm](https://github.com/lsalzman/iqm)). If `iqm` isn't on your
  `PATH`, the skill clones it and builds it with `make`, so you need `git`, `make` and a C++ compiler.
- **Python 3**, for the config checker.
- **Optional:** a built client (`src/redeclipse_linux`). With one, the skill loads the finished
  model in the real engine to check for errors. A game window opens for a few seconds.

## Using `/redeclipse-mapmodel`

Describe the model. The skill infers or asks about what it needs: behaviour, size, mounting
and which `data/<pack>` it goes in.

```
/redeclipse-mapmodel an animated claude code mascot
/redeclipse-mapmodel a spinning fan blade trap for a vent, 32 units across
/redeclipse-mapmodel a sliding blast door that opens when triggered
/redeclipse-mapmodel add a breathing animation to misc/alien_egg
```

Claude Code also picks the skill on its own when you ask for a mapmodel in plain words.

What it does:

1. **Builds** the model in headless Blender at true world size (1 unit = 1 world unit; a player
   is 20.4 tall). The origin sits where the entity places it.
2. **Rigs and animates** each part on its own bone, at its real pivot.
3. **Exports** to IQE, then **previews** a contact sheet. The sheet shows the bind pose and key
   frames of every animation, with a floor plane and a player-sized figure for scale.
4. **Compiles** to `.iqm` and writes `iqm.cfg`. It reuses textures already in `data/` (or
   bundles flat colours), and binds actions to engine anims: `mapmodel`, `trigger on`,
   `trigger off`, `walk forward`.
5. **Checks** the config (texture paths, mesh names, anim bindings), then loads it in the engine.
6. **Reports** paths, sizes, pivots, timings and collision. It also says how to use the model:
   append `mapmodel "<pack>/<name>"` to the map's `.cfg`.

Each `data/<pack>` is a separate git submodule, so commit new models in that pack's repo.

### Bundled scripts

All in `.claude/skills/redeclipse-mapmodel/scripts/`, and usable on their own:

| Script | Run with | Purpose |
|---|---|---|
| `export_iqe.py` | imported inside Blender | Exports meshes, armature and actions to `.iqe`, one mesh per material. Static props work too. Includes `set_linear()` for constant-speed loops. |
| `render_preview.py` | `blender --background --python render_preview.py -- model.iqe out.png [--scale 100] [--no-anim]` | Renders the contact sheet from the exported file |
| `check_cfg.py` | `python3 check_cfg.py data/<pack>/<name>` | Checks an `iqm.cfg` the way the engine reads it. Missing textures are silent in-game, so check here. |

## Examples

- [`examples/clawd`](examples/clawd): an animated Claude Code mascot made with `/redeclipse-mapmodel`. It includes the build script, the compiled model, `iqm.cfg` and the preview sheet.
- [`examples/ventfan`](examples/ventfan): a 32-unit spinning vent fan trap textured with existing `dc` metals and a hazard ring. It includes the build script, the compiled model, `iqm.cfg` and the preview sheet.
- [`examples/blastdoor`](examples/blastdoor): a sliding blast door that opens when triggered, with collision timed to the trigger. It includes the build script, the compiled model, `iqm.cfg` and the preview sheet.

## Adding skills

Each skill is a folder under `.claude/skills/<name>/` with a `SKILL.md`. The folder name becomes
the `/<name>` command. Pull requests are welcome.

## License

zlib, see [LICENSE](LICENSE).
