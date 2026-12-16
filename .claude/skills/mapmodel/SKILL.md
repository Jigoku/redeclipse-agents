---
name: mapmodel
description: Builds, rigs, animates, previews, and compiles procedural mapmodels into binary .iqm format with an iqm.cfg that reuses existing Red Eclipse data/ textures. It can also add animation to existing models. Use whenever asked to create, rig, or animate a 3D mapmodel, trap, door, moving obstacle, or static prop for Red Eclipse, or to animate a mapmodel that already ships.
---

# Red Eclipse mapmodel pipeline (Blender -> IQE -> IQM)

Scripts live in `.claude/skills/mapmodel/scripts/` (below: `$SKILL/scripts`; use the
absolute path inside Blender). Write build scripts, `.iqe` files and previews to a scratch
directory (`$SCRATCH`), never into the repo. Only the final `.iqm` and `iqm.cfg` go into `data/`.

## 0. Tools
- `blender --version`: 3.6 or newer (tested on 5.3).
- `iqm` compiler (Lee Salzman's): `command -v iqm`. If it is missing, build it once:
  `git clone --depth 1 https://github.com/lsalzman/iqm "$SCRATCH/iqm" && make -C "$SCRATCH/iqm"`.
  Then use `$SCRATCH/iqm/iqm`.

## 1. Pin down the request before modelling
Decide and write down these four things. Ask the user only about what you can't infer:
1. **Behaviour:** static prop, always-looping (`mapmodel` anim), or trigger-driven (`trigger on`/`trigger off`).
2. **Size in world units.** A player is **20.4 units tall with a 4.25 radius**. A doorway for one
   player is about 12 wide and 24 tall. Map grid cubes are 2^gridpower units (8, 16, 32...).
3. **Mounting:** floor, wall or ceiling. This sets where the origin goes (section 2).
4. **Destination:** `data/<pack>/<name>/` (or `data/<pack>/models/<name>/`, as `dc` does). Each
   `data/<pack>` is its own git submodule, and new files are committed there, not in this repo.
   Don't invent a new top-level `data/` folder. If no pack is given, ask.

## 2. Engine facts (verified against src/engine)
- **Units:** 1 model unit = 1 world unit at `mdlscale 100` (scale = percent / 100). Build at true
  world size and keep `mdlscale 100`. Mappers can still rescale per entity (`scale` attribute).
- **Origin = entity position.** The mapmodel entity places the model's origin where the mapper
  clicks. Floor props must have their origin at the **base centre, with the lowest point at
  z = 0**. Otherwise they sink into or float above the floor. Wall props put the origin on
  the mounting face, and ceiling props put it at the top.
- **Axes:** Blender Z-up is correct. The engine mirrors Y on load to match its own handedness,
  and the exporter already matches that, so don't flip anything yourself. Mappers turn models
  with the entity `yaw`, so just report which way the front faces.
- **Collision:** the default (`mdlcollide 1`) is an oriented box around the **bind pose**.
  `mdlellipsecollide 1` uses a cylinder, `mdltricollide 1` uses the triangles, and `mdlcollide 0`
  turns collision off. **Bone animation never moves collision.** It stays the bind-pose shape.
  - **Triggered models switch it, though** (`mapmodelvisible` in `src/engine/renderva.cpp`).
    Collision drops 0.5 s (`TRIGGERDELAY`) after `trigger on` and returns 0.5 s after
    `trigger off`, unless the entity's `flags` attribute has `NOTRIGCOL` (8) set. So doors and
    gates keep `mdlcollide 1`, but time `open` and `close` to about 0.5 s so the visuals match.
  - Untriggered moving obstacles (fans, grinders) can't do this. Choose `mdlcollide 0` and tell
    the user that clipping and damage are up to the map, or keep moving parts outside the box.
- **Animation playback** (`getmapmodelstate` in `src/engine/renderva.cpp`):
  - An untriggered mapmodel loops its `mapmodel` anim at the anim's fps. The entity's `aspeed`
    attribute scales the speed (percent), and its `anim` attribute can choose another anim by
    index in `animnames[]` (`src/game/game.h`). Existing models use `walk forward` as a
    secondary loop.
  - When a linked trigger fires, the model plays `trigger on` (or `trigger off`) **once, for
    1000 ms** (`TRIGGERTIME`), and then holds that anim's **last frame**. So keep trigger anims
    ≤ 1 s, make `trigger on` end in the "on" pose and make `trigger off` end in the rest pose.
  - Valid names are only those in `animnames[]`. There is no `trigger loop`, `open` or `spin`
    name: those are the names of the *actions inside the .iqm*, which you bind to engine names.

## 3. Build in headless Blender
Write `$SCRATCH/build_<name>.py` and run `blender --background --python $SCRATCH/build_<name>.py`.
1. `bpy.ops.wm.read_factory_settings(use_empty=True)`.
2. Model at world size with the origin as in section 2. Apply scale and rotation to every mesh
   (`transform_apply`), and keep the armature at the world origin, unrotated and unscaled.
3. **Materials = mesh parts.** Each Blender material becomes one IQE mesh named after the material.
   `iqm.cfg` skins by that name. Use short names (`body`, `blades`, `trim`). One material is fine
   for a single surface.
4. **UVs:** match map texel density. A world texture tiles every `width_px * texscale / 8` world
   units, where `texscale` comes from the pack's `textures.cfg` and defaults to 1. For example,
   2048 px at `texscale 0.125` tiles every 32 units. Box- or cube-project, then scale UVs so
   1.0 UV spans that many units.
5. **Rig (animated models only):** an armature with a `Root` bone at the origin, plus one
   child bone per moving part, with its head at the exact pivot (hinge line, axle centre).
   - **A pose bone rotates about its own axes, and its local Y runs head to tail.** Point each
     bone along its rotation axis (a vertical hinge has head (x,y,0), tail (x,y,4)) and key the
     rotation about **Y**. For example, `rotation_euler = (0, angle, 0)` turns about the bone.
     Keying Z on a vertical bone tips the part over. The sign follows the right-hand rule about
     head to tail. Mirrored parts (left and right arms on bones pointing the same way) need
     opposite signs, so check the direction in the preview.
   - Rigid parts: put each part's vertices in a vertex group named after its bone, with weight
     1.0, and add an Armature modifier. Separate objects are fine: pass them all as a list.
     The exporter warns about vertices with no weight. Assign groups *after* applying booleans or
     other modifiers that add vertices, because new vertices get no weight.
6. **Actions:** one `bpy.data.actions` entry per state (`open`, `close`, `spin`). Key with
   `pose_bone.keyframe_insert(...)` while that action is assigned. Set `act.use_fake_user = True`.
   - Constant-speed motion (spinners, conveyors) needs `set_linear(act)` from `export_iqe`.
     Blender 5 has no `Action.fcurves`, and keys default to BEZIER easing.
   - Loops: key the last frame equal to frame 0 (for example 0 to 360°) and list the action in
     `loops=`. The exporter drops that duplicate frame, so the loop doesn't stall.
7. Export:
   ```python
   import sys; sys.path.append("<abs>/.claude/skills/mapmodel/scripts")
   from export_iqe import export_scene_to_iqe, set_linear
   export_scene_to_iqe("$SCRATCH/<name>.iqe", [body_obj, blade_obj], armature_obj,
                       actions=["open", "close", "spin"], fps=30, loops=["spin"])
   # Static prop: export_scene_to_iqe("$SCRATCH/<name>.iqe", prop_obj)
   ```
   Read its summary: tris per material, frames and seconds per anim, bounding box, and warnings.

## 4. Preview and iterate (do this before compiling)
```bash
blender --background --python $SKILL/scripts/render_preview.py -- $SCRATCH/<name>.iqe $SCRATCH/<name>_preview.png --scale 100
```
The script re-poses the exported IQE itself. It tiles the bind pose and the first, middle and
last frames of every anim. Each material gets its own colour, a floor plane sits at z=0 and a
player-sized cylinder stands beside the model. View the PNG and check:
- The part pivots about the right point and axis, and the end poses are correct.
- The model rests on the floor and its size against the player is right.
- Materials are split as you intended.
- Moving parts are big enough to read. A near-cubic block turning about its own edge looks
  like it barely moved.
Fix the build script and repeat. Use `--no-anim` for a single bind-pose image, and
`--hide collide` to skip meshes that never render (for example a `tricollide` collision mesh).

## 5. Compile
```bash
mkdir -p data/<pack>/<name>
iqm data/<pack>/<name>/mesh.iqm $SCRATCH/<name>.iqe
```
`iqm` prints `exported: ...` when it succeeds.

## 6. Textures and `iqm.cfg`
Look for existing texture sets. (Flat-colour or stylised models can instead ship small textures
of their own in the model folder.) Texture packs are `data/<pack>/` folders, and many keep them in
`data/<pack>/textures/`:
```bash
find data -path data/maps -prune -o -type f \( -iname '*metal*' -o -iname '*steel*' -o -iname '*rust*' \) -print | grep -v '/maps/' | sort | head -40
```
Pick a diffuse texture and its normal map (`_n`, `_nm`, `_norm`), plus `_s`/`_spec` if wanted.
**Path rules** (`makerelpath` in `src/shared/stream.cpp`):
- A plain path is relative to **the model's folder**: `"diff.png"`, `"../other/diff.png"`.
- A leading `/` makes it relative to `data/`: `"/dc/textures/metal3/metal3_diff.png"`. Use this
  for shared textures. Never write `"data/..."`, and never write `"textures/..."` expecting a
  root path.

**Mask texture channels:** model masks use **R = specular, G = glow, B = envmap**, and glow
defaults to 300%. Map spec maps (`_s`, `_spec`) are greyscale, so as a mask they make the whole
model glow. When the mask is a greyscale spec map, add `mdlglow 0`, or leave the mask out.

```cfg
iqmload mesh.iqm

// one iqmskin/iqmbumpmap per material name; * means every mesh
iqmskin body "/dc/textures/metal3/metal3_diff.png" "/dc/textures/metal3/metal3_spec.png"
iqmbumpmap body "/dc/textures/metal3/metal3_norm.png"
iqmskin blades "/dc/textures/metal2/metal2_diff.png"
iqmbumpmap blades "/dc/textures/metal2/metal2_norm.png"

// iqmanim <engine anim name> "<file>.iqm:<action name>" <fps>
iqmanim "mapmodel"    "mesh.iqm:spin"  30   // idle loop when not triggered
iqmanim "trigger on"  "mesh.iqm:open"  30   // <= 1 s, ends open
iqmanim "trigger off" "mesh.iqm:close" 30   // <= 1 s, ends closed

mdlscale 100
mdlspec 50
mdlglow 0        // the masks above are greyscale spec maps
mdlcollide 1     // triggered models lose collision while on; untriggered movers may need 0
```
The anim file **must** include `mesh.iqm:` in front of the action name. A bare `"open"` is
looked up as a file named `open` and fails with "Could not load iqm anim file". Static props
omit every `iqmanim`.

## 6b. Verify
1. `python3 $SKILL/scripts/check_cfg.py data/<pack>/<name>` resolves every texture the way the
   engine does. **A missing texture never errors in-game.** It also checks mesh names against
   the `.iqm`, and that every anim binding names a real engine anim and a real action. Fix
   everything until it reports 0 problems.
2. If a built client exists (`src/redeclipse_linux`), load the model in the real engine with a
   throwaway home folder. It opens a window briefly:
   ```bash
   ./src/redeclipse_linux -h$SCRATCH/rehome -g$SCRATCH/re.log \
     -x'echo (concat MDLTEST (modeleditformat <pack>/<name>)); quit'
   grep -E "MDLTEST|Could not|not find|Empty mesh" $SCRATCH/re.log
   ```
   `MDLTEST iqm` with no other lines means it loaded. A model staged outside `data/` can be
   loaded by adding `-p<dir that contains <pack>/<name>>`.
3. **See it in the engine.** `ingame_shots.py` builds a lit test map, places the models, and
   saves thumbnails (and GIFs of anims) through the engine's own renderer. This catches what the
   Blender preview can't: textures, normal maps, the mask and glow, lighting and the real scale.
   ```bash
   python3 $SKILL/scripts/ingame_shots.py $SCRATCH/shots -p $SCRATCH/staged \
     "<pack>/<name>" \
     "<pack>/<name>:anim=trigger on,label=<name>_open" \
     "<pack>/<name>:anim=mapmodel,gif" \
     "<pack>/<name>:anim=trigger on+trigger off,gif"
   ```
   Each argument is one shot: a model folder, plus `:key=value,...` options:
   - `anim=` takes an engine anim name. It defaults to `mapmodel` if the model binds one.
   - `at=MS|end` sets the time of a still. It defaults to `end` for trigger anims, which shows the
     held "on" pose.
   - `gif` records the anim instead of a still. A looping anim gives one loop. Any other anim plays
     through, then holds its last frame for `hold=` ms (default 600).
   - `+` chains anims in one GIF: `anim=trigger on+trigger off,gif` opens, holds, closes, holds.
   - `view=AZ/EL` sets the camera angle. Azimuth 0 looks at the model's +Y side.
   - `zoom=`, `fov=`, `yaw=` and `label=` adjust the camera, the entity and the file name.

   Cameras frame each model's bind-pose bounds on their own, so a flat model wants a steeper
   view (`view=40/50`). The engine output is 256 px by default (`--size`). A game window opens
   for about 30 s, and `--keep` keeps the map. View the results, and fix and rerun as needed.
4. **Quick thumbnails, no map:** the `preview` skill's `model_thumbs.py` draws models as the
   game's menus do, in a few seconds, one image each plus a captioned grid. Use it for fast looks
   while iterating, README thumbnails, comparing variants, and **LODs**, which no preview switches
   to on its own: name the LOD folder.
   ```bash
   python3 <skills>/preview/scripts/model_thumbs.py $SCRATCH/thumbs -p $SCRATCH/staged \
     "<pack>/<name>" "<pack>/<name>:anim=mapmodel,gif" "<pack>/<name>/lod1:label=<name>_lod1"
   ```
   Options are `yaw=`/`pitch=`/`roll=`, `anim=`, `at=`, `gif` with `frames=`/`dur=`, `offset=`, `fov=`,
   `bg=` and `label=`. The model is framed on its own bounds, under flat light, with no floor, so
   scale, lighting and trigger timing still need `ingame_shots.py`. See the preview skill.

## 6c. Animating an existing model
When the request changes a model that already ships, such as "add a breathing animation to
misc/alien_egg":
- **It may already be in maps.** Run `grep -l '<pack>/<name>' data/maps/*.cfg`. Binding to
  `mapmodel` changes every placed copy. Ask whether to do that, or to bind the anim to
  `walk forward` (opt-in through the entity's `anim` attribute), or to make a new model.
- **Format order:** the engine tries `md2`, `md3`, `md5`, `obj`, `smd`, then `iqm` configs, and
  the first that loads wins. Converting an OBJ means removing its `obj.cfg` (and the one in
  every LOD folder). Leave the `.obj` files as source.
- **Keep it in place exactly.** The OBJ loader shows a vertex `(x,y,z)` at `(z,-x,y)`. After
  Blender's OBJ import, rotate the meshes 90° about Z, then check that the converted vertices
  match the originals. Keep the original `mdlscale` and every other setting, so the model looks
  and sits exactly as before.
- **Carry everything over:** the LOD folders (`mdllodpixels`, each with its own cfg and the same
  rig), and collision meshes. `objtricollide collide` becomes `iqmtricollide collide`, with the
  mesh weighted fully to `Root` and a material named `collide`.
- **The IQM loader ignores bone scale**, so a swell or pulse can't scale a bone. Instead, push a
  few bones outward from the centre and weight each vertex by its direction from the centre.
  Keep the underside on `Root` so the base doesn't lift off the floor.

## 7. Hand-off
Report to the user:
- The output paths, and the submodule they need to commit in.
- Texture paths, the anim bindings with frames, seconds and loop status, and the bone pivots.
- World-unit size and player heights, mounting and front-facing direction, and the collision
  choice and its consequences.
- How a mapper uses it: add `mapmodel "<pack>/<name>"` to the map's `.cfg`, **appended at the
  end**. The entity's `type` attribute is the list index, so inserting renumbers every existing
  mapmodel. For trigger anims, link the mapmodel to a trigger entity.
- Show the preview PNG, and the in-game shots or thumbnails if you made them.
