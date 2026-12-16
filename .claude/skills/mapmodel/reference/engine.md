# Mapmodel engine facts (checked against src/engine)

## Units, origin, axes
- 1 model unit is 1 world unit at `mdlscale 100` (scale = percent / 100). Build at true world size
  and keep `mdlscale 100`. Mappers can still rescale per entity (the `scale` attribute).
- **The origin is the entity position**: the model's origin goes where the mapper clicks. Floor
  props have their origin at the **base centre, with the lowest point at z = 0**, or they sink into
  or float above the floor. Wall props put the origin on the mounting face. Ceiling props put it at
  the top.
- Blender Z-up is correct. The engine mirrors Y on load to match its own handedness, and the
  exporter already matches that, so don't flip anything yourself. Mappers turn models with the
  entity `yaw`, so just report which way the front faces.

## Collision
- The default (`mdlcollide 1`) is an oriented box around the **bind pose**. `mdlellipsecollide 1`
  uses a cylinder, `mdltricollide 1` the triangles, and `mdlcollide 0` turns collision off.
  **Bone animation never moves collision.** It stays the bind-pose shape.
- **Triggered models switch it, though** (`mapmodelvisible` in `src/engine/renderva.cpp`).
  Collision drops 0.5 s (`TRIGGERDELAY`) after `trigger on` and returns 0.5 s after `trigger off`,
  unless the entity's `flags` attribute has `NOTRIGCOL` (8) set. So doors and gates keep
  `mdlcollide 1`, but time `open` and `close` to about 0.5 s so the visuals match.
- Untriggered moving obstacles (fans, grinders) can't do this. Choose `mdlcollide 0` and tell the
  user that clipping and damage are up to the map, or keep moving parts outside the box.

## Animation playback (`getmapmodelstate` in `src/engine/renderva.cpp`)
- An untriggered mapmodel loops its `mapmodel` anim at the anim's fps. The entity's `aspeed`
  attribute scales the speed (percent), and its `anim` attribute can choose another anim by index
  in `animnames[]` (`src/game/game.h`). Existing models use `walk forward` as a secondary loop.
- When a linked trigger fires, the model plays `trigger on` (or `trigger off`) **once, for
  1000 ms** (`TRIGGERTIME`), then holds that anim's **last frame**. So keep trigger anims at 1 s
  or less, end `trigger on` in the "on" pose, and end `trigger off` in the rest pose.
- Valid names are only those in `animnames[]`. There is no `trigger loop`, `open` or `spin`: those
  are names of *actions inside the .iqm*, which you bind to engine names.

## Rigging details
- **A pose bone rotates about its own axes, and its local Y runs head to tail.** Point each bone
  along its rotation axis (a vertical hinge has head (x,y,0) and tail (x,y,4)) and key rotation
  about **Y**: `rotation_euler = (0, angle, 0)`. Keying Z on a vertical bone tips the part over.
  The sign follows the right-hand rule about head to tail. Mirrored parts (left and right arms on
  bones pointing the same way) need opposite signs, so check the direction in the preview.
- **The IQM loader ignores bone scale.** A swell or pulse can't scale a bone (see
  `existing-models.md` for the workaround).
- Blender 5 has no `Action.fcurves`, and keys default to BEZIER easing: `set_linear(act)` from
  `export_iqe` makes constant-speed motion.

## Texture paths (`makerelpath` in `src/shared/stream.cpp`)
- A plain path is relative to **the model's folder**: `"diff.png"`, `"../other/diff.png"`.
- A leading `/` makes it relative to `data/`: `"/dc/textures/metal3/metal3_diff.png"`. Never write
  `"data/..."`, and never write `"textures/..."` expecting a root path.
- The engine tries the extensions `""`, `.png`, `.tga`, `.jpg` and `.bmp` (`textureexts[]`).
- Masks: **R = specular, G = glow, B = envmap**, and glow defaults to 300%. A map spec map (`_s`,
  `_spec`) is greyscale, so as a mask it makes the whole model glow. Add `mdlglow 0` or leave the
  mask out.

## Loading
- The engine tries `md2`, `md3`, `md5`, `obj`, `smd`, then `iqm` configs, and the first that
  loads wins.
- `mdllodpixels <folder> N` loads `<model>/<folder>/iqm.cfg` and draws it once the model is under
  N pixels wide (`addlod()` in `src/engine/animmodel.h`).
- Load test, without shots: `./src/redeclipse_linux -h$SCRATCH/rehome -g$SCRATCH/re.log
  -x'echo (concat MDLTEST (modeleditformat <pack>/<name>)); quit'`, then
  `grep -E "MDLTEST|Could not|not find|Empty mesh" $SCRATCH/re.log`. `MDLTEST iqm` with no other
  lines means it loaded. Add `-p<root>` for a staged model.
