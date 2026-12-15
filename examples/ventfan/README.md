# Vent fan trap

Made with `/redeclipse-mapmodel spinning fan blade trap for a vent, 32 units across`.

![in-game](ingame.png) ![spinning in-game](ingame_spin.gif)

In the engine (made with `ingame_shots.py`). The Blender preview sheet, with the bind
pose and key frames of each action:

![preview](preview.png)

A square housing, 32 × 32 × 8 world units, with a round opening (radius 14). Inside are cross
struts, a motor block and a four-blade rotor (blades tilted 25°, tips 0.6 inside the opening).
A hazard-stripe ring runs around the top edge. It has 560 triangles.

- **Mounting:** sits on the floor, base at z=0, spins about +Z. Set the entity's pitch to 90 or
  180 for a wall or ceiling vent.
- **Textures:** existing `data/` textures, no files bundled:

  | Part | Texture |
  |---|---|
  | Housing | `/dc/textures/metal3` (diffuse, normal, spec) |
  | Blades | `/dc/textures/metal1` (diffuse, normal, spec) |
  | Rim ring | `/decals/molexted/hazard.png` |

  UVs repeat every 32 units, matching these textures on map walls. `mdlglow 0`, because the dc
  spec maps are greyscale.
- **Collision:** off (`mdlcollide 0`). A box would cover the opening, so the map's vent shaft
  has to provide the walls, and any damage has to come from the map too.

| Action | Bound to | Speed |
|---|---|---|
| `spin` | `mapmodel` (default) | 2 turns/s, 0.5 s loop |
| `idle` | `walk forward` (entity `anim` = 1) | 0.5 turns/s, 2 s loop |

The rotor turns on one bone, `Rotor`, with its pivot at (0, 0, 4.2). The entity's `aspeed`
attribute scales the speed.

## Files
- `build_ventfan.py`: the Blender build script the skill wrote
- `mesh.iqm`, `iqm.cfg`: the finished mapmodel
- `preview.png`: the skill's contact sheet

## Use it
Copy `mesh.iqm` and `iqm.cfg` into a pack, for example `data/<pack>/ventfan/`. Then append
`mapmodel "<pack>/ventfan"` to the end of a map's `.cfg`.

## Rebuild it
From the repo root:
```bash
blender --background --python examples/ventfan/build_ventfan.py
iqm examples/ventfan/mesh.iqm examples/ventfan/ventfan.iqe
```

## License
The model, its textures and images are licensed under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The build script is zlib.
