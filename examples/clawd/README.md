# Clawd: an animated Claude Code mascot

Made with `/redeclipse-mapmodel` from the prompt *"test the skill by making an animated claude code mascot"*.

![in-game](ingame.png) ![walking in-game](ingame_walk.gif)

In the engine (made with `ingame_shots.py`). The Blender preview sheet, with the bind
pose and key frames of each action:

![preview](preview.png)

A blocky crab, about 20 × 8 × 13 world units (two-thirds of a player's height). It stands on
the floor and faces −Y in Blender, which is +Y in-engine. It has 108 triangles, two materials
(`body`, `eyes`) and 8 bones.

| Action | Bound to | Length |
|---|---|---|
| `idle` (breathing bob, arm sway) | `mapmodel` | 2 s loop |
| `walk` (diagonal leg pairs) | `walk forward` (entity `anim` attribute 1) | 1 s loop |
| `raise` (arms up and a wave, ends raised) | `trigger on` | 0.83 s |
| `lower` (arms back down) | `trigger off` | 0.53 s |

## Files
- `build_clawd.py`: the Blender build script the skill wrote
- `mesh.iqm`, `iqm.cfg`, `skin.png`, `eyes.png`: the finished mapmodel
- `preview.png`: the skill's contact sheet (bind pose plus key frames of each anim; the player-sized cylinder is for scale)

## Use it
Copy this folder into a pack, for example `data/misc/clawd/` (or `data/<pack>/clawd/`). Then
append `mapmodel "misc/clawd"` to a map's `.cfg`.

## Rebuild it
From the repo root:
```bash
blender --background --python examples/clawd/build_clawd.py
iqm examples/clawd/mesh.iqm examples/clawd/clawd.iqe
```

## License
The model, its textures and images are licensed under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The build script is zlib.
