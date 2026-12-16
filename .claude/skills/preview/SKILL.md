---
name: preview
description: Renders Red Eclipse models in the engine's own model preview, as the menus draw them, with no map: still or animated thumbnails, one image each plus a captioned grid. Use to preview or thumbnail a mapmodel or vanity, or to compare model variants and LODs.
---

# Engine model previews (no map)

`scripts/model_thumbs.py` draws models with `uimodelpreview`, the widget the game's menus use
(the vanity selector, the editor's model list). The game loads no map, so a run is a few seconds:
about 3 s, plus 1.3 s a still, plus a GIF's length. The `/vanity` and `/mapmodel` skills use this
skill's scripts. Run from the root of a redeclipse-base clone with a built client
(`src/redeclipse_linux`). Pillow is needed. A full-screen game window opens while it runs.

```bash
python3 $PSKILL/scripts/model_thumbs.py $SCRATCH/thumbs -p $SCRATCH/stage \
    "misc/butterfly:anim=mapmodel,gif,dur=1500" \
    "snipergoth/robot-worker:yaw=300,pitch=-20" \
    "vanities/halo/head/default/male:yaw=0,pitch=-30,label=halo" \
    "vanities/halo/head/default/male/lod1:yaw=0,pitch=-30,label=halo_lod1"
```
Each argument is one model, named as the engine loads it (relative to a data root: the folder
holding its `iqm.cfg`), with `:key=value,...` options: `yaw=`/`pitch=`/`roll=` (default 330, -15, 0),
`offset=X/Y/Z` (`uipreviewtranslate`), `anim=` (an anim name the cfg binds), `at=MS`, `gif` with
`frames=`/`dur=`, `fov=` (default 20), `bg=RRGGBB` (default black, as the menus) and `label=`.
It writes `<label>.png` or `.gif` for each (`--size`, default 256) and `grid.png` with them all,
captioned (`--grid NAME`, `--cols N`). `-p DIR` adds a data root searched before `data/`, for
staged models. `--keep` keeps the throwaway home folder and its raw screenshots. View every image.

What it shows, and what it doesn't:
- The model framed on its own bounding box, as the menus frame it, so every model fills the square.
  World scale, placement and the floor don't show: `/mapmodel`'s `ingame_shots.py` builds a lit map
  for those.
- Textures, masks, glow, envmaps and animated composite textures, under the preview's flat light.
- **Never a LOD**: previews set `MDL_NOLOD` (`rendermodel()` in `src/engine/rendermodel.cpp`). To see
  a LOD, name its folder (`.../lod1`).
- GIF frames each hold the anim at their own time (`uimodelpreviewanimtime`), so they play evenly.
  Composite textures and glow pulses run on the real clock, which the frames don't keep to.
- Which way yaw, pitch and roll turn a model depends on its axes: try a few side by side.

## How the runs work (`scripts/engine_preview.py`)
Shared by `model_thumbs.py`, `/vanity`'s `vanity_shots.py` and `vanity_thumbs.py`. Reuse it for any
new preview script:
- **No map.** The client gets a fresh home folder each run. Its `autoexec.cfg` names the player,
  because the first-run welcome opens only for a player with no name, and sets `cursorblend 0` to
  hide the mouse pointer. While no map is loaded the main menu reopens itself, so close it
  (`PRE_SHOT`: `hideui main; hideui main_overlay`) at least about 500 ms before a screenshot, so
  it has faded out.
- **Chain the steps** (`chain(steps)`), don't schedule them at fixed times. A screenshot holds the
  game up about 150 ms, and a model's first load stalls frames. Commands scheduled at fixed times
  then fire late together, so a shot shows the model before or nothing. In a chain each step waits
  its delay after the step before it has run. Show every model once before the first shot, so
  each one is loaded.
- **Crop by a known colour** (`crop_to_colour`): put the preview on a backdrop of its own colour
  and crop to it. Other panels can show around it when no map is drawn.
- The client must end by echoing `engine_preview.DONE` and quitting. `chain()` does that.
