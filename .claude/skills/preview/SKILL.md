---
name: preview
description: Renders Red Eclipse models in the engine: menu-style thumbnails with no map, or in-game shots on a lit test map, as stills or GIFs plus a captioned grid. Use to preview or thumbnail a mapmodel or vanity, compare variants and LODs, or check scale, lighting and trigger anims in game.
---

# Engine previews

Run from the root of a redeclipse-base clone with a built client (`src/redeclipse_linux`) and
Pillow. The client runs headless on the GPU and silent (`engine_preview.py` uses SDL's `offscreen`
driver), so no window opens. If a script warns about `llvmpipe`, it fell back to software rendering. Scripts are in `.claude/skills/preview/scripts/`
(`$PSKILL` below). Write output to the scratch folder (`$SCRATCH`). `-p DIR` adds a data root,
searched before `data/`, for staged models. Each script prints its full options with `-h`.
Where a script writes a `grid.png`, view that first and open a single image only for a closer look;
otherwise view every image it writes. Link the ones the user should see (see "Showing images to the
user").

For a model being built with `/mapmodel` or `/vanity`, run these only after the user has approved
its Blender preview: for a mapmodel its `render_preview.py` sheet, and for a vanity both of its
reviews, the design (`render_preview.py`) and then the placement (`vanity_fit.py`). Shipped models
can be previewed any time.

| Script | Shows | Time |
|---|---|---|
| `model_thumbs.py` | The model as the menus draw it (`uimodelpreview`), framed on its own bounds, under flat light, with no map | about 3 s, plus 1.3 s a still |
| `ingame_shots.py` | The model placed on an empty lit map: real scale, floor, shadows, world lighting, trigger timing | about 15 s |

## Showing images to the user
Reading an image shows it to you, not to the user. **Every image they should see goes in your
message as a markdown link with its absolute path**, such as
`[walkie_talkie_preview.png](/tmp/.../scratchpad/walkie_talkie_preview.png)`, one per line, with a
few words on what it shows. The link is clickable in the IDE and opens the image there, and
in a terminal the absolute path can still be opened. Never name an image by its filename alone
or by a folder followed by filenames. View each image yourself before you link it.

## Menu thumbnails: `model_thumbs.py`
```bash
python3 $PSKILL/scripts/model_thumbs.py $SCRATCH/thumbs -p $SCRATCH/stage \
    "misc/butterfly:anim=mapmodel,gif,dur=1500" "snipergoth/robot-worker:yaw=300,pitch=-20" \
    "vanities/halo/head/default/male/lod1:yaw=0,pitch=-30,label=halo_lod1"
```
Each argument is a model folder as the engine loads it, plus `:key=value,...` options
(`yaw=`/`pitch=`/`roll=`, `offset=`, `anim=`, `at=`, `gif` with `frames=`/`dur=`, `fov=`, `bg=`,
`label=`). It writes `<label>.png` or `.gif` for each and `grid.png` with them all.
- Every model fills the square, so world scale doesn't show.
- **A preview never shows a LOD** (`MDL_NOLOD` in `rendermodel()`). Name the LOD's folder (`.../lod1`).
- Composite textures and glow pulses run on the real clock, not the GIF's frame times.
- Which way yaw, pitch and roll turn a model depends on its axes, so try a few side by side.

## In-game shots: `ingame_shots.py`
```bash
python3 $PSKILL/scripts/ingame_shots.py $SCRATCH/shots -p $SCRATCH/stage \
    "<pack>/<name>" "<pack>/<name>:anim=mapmodel,gif" \
    "<pack>/<name>:anim=trigger on,label=<name>_open" "<pack>/<name>:anim=trigger on+trigger off,gif"
```
The options are `anim=` (an engine anim name, default `mapmodel` if bound), `at=MS|end` (default
`end` for trigger anims, the held pose), `gif`, and `+` to chain anims in one GIF. There is also
`hold=`, `frames=`, `up=UNITS` (raises a flying model off the floor), `view=AZ/EL` (azimuth 0 looks at the model's +Y side; a flat model wants
`view=40/50`), `zoom=`, `fov=`, `yaw=` (the entity's) and `label=`. `--keep` keeps the home folder
and its `maps/showcase.mpz`.

## Writing a new preview script
Use `engine_preview.py` (`run`, `chain`, `crop_to_colour`, `save_gif`). Its docstring explains why
steps are chained rather than timed, and how to keep the menu and pointer out of the shots.
