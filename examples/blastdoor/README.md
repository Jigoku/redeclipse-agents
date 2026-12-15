# Sliding blast door

Made with `/redeclipse-mapmodel a sliding blast door that opens when triggered`.

![closed, in-game](ingame_closed.png) ![open, in-game](ingame_open.png) ![opening and closing in-game](ingame_cycle.gif)

In the engine (made with `ingame_shots.py`). The Blender preview sheet, with the bind
pose and key frames of each action:

![preview](preview.png)

A 32 × 32 × 8 frame around an opening 24 wide by 26 tall (a player is 20.4 tall). Two 3-deep
leaves meet in the middle, each with raised ribs and a hazard-stripe band. The underside of
the top beam has a hazard lip. It has 214 triangles.

- **Mounting:** stands on the floor (base at z=0), front faces −Y. Fully open, each leaf slides
  12 units sideways into the wall, so the wall needs 12 units of solid on each side of the
  frame to hide them. No pocket cut is needed.
- **Textures:** existing `data/` textures, no files bundled:

  | Part | Texture |
  |---|---|
  | Frame | `/dc/textures/metal3` (diffuse, normal, spec) |
  | Leaves | `/dc/textures/metalplates4` (diffuse, normal, spec) |
  | Stripes | `/decals/molexted/hazard.png` |

  UVs repeat every 32 units, matching these textures on map walls. `mdlglow 0`, because the dc
  spec maps are greyscale.
- **Collision:** normal (`mdlcollide 1`), and the door is still walkable once it's open. The
  engine turns a triggered model's collision off 0.5 s after `trigger on` and back on 0.5 s
  after `trigger off`. The anims are timed to match. Setting `NOTRIGCOL` (8) in the entity's
  `flags` keeps it solid even when open.

| Action | Bound to | Length | Motion |
|---|---|---|---|
| `open` | `trigger on` | 16 frames, 0.53 s | a small unlatch jolt, then slides fully open |
| `close` | `trigger off` | 16 frames, 0.53 s | slides shut and seats |

The bones are `LeafL` and `LeafR`, both starting at (0, 0, 13), each sliding along its own
side. Before any trigger, the door shows its rest pose, which is closed.

## Files
- `build_blastdoor.py`: the Blender build script the skill wrote
- `mesh.iqm`, `iqm.cfg`: the finished mapmodel
- `preview.png`: the skill's contact sheet (rest pose, then key frames of open and close)

## Use it
Copy `mesh.iqm` and `iqm.cfg` into a pack, for example `data/<pack>/blastdoor/`. Then append
`mapmodel "<pack>/blastdoor"` to the end of a map's `.cfg`, and link the mapmodel entity to a
trigger entity.

## Rebuild it
From the repo root:
```bash
blender --background --python examples/blastdoor/build_blastdoor.py
iqm examples/blastdoor/mesh.iqm examples/blastdoor/blastdoor.iqe
```

## License
The model, its textures and images are licensed under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The build script is zlib.
