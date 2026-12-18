---
name: mapmodel
description: Builds, rigs, animates, previews and compiles procedural mapmodels into .iqm, with an iqm.cfg that reuses Red Eclipse data/ textures, and adds animation to models that already ship. Use whenever asked to create, rig or animate a 3D mapmodel, trap, door, moving obstacle or static prop for Red Eclipse.
---

# Red Eclipse mapmodel pipeline (Blender -> IQE -> IQM)

Work from the root of a redeclipse-base clone. `$SKILL` is `.claude/skills/mapmodel` (use its
absolute path inside Blender), `$PSKILL` is `.claude/skills/preview`, and `$SCRATCH` is the scratch
folder. Build scripts, `.iqe` files, staging and previews go in `$SCRATCH`. Only the final `.iqm`,
`iqm.cfg` and any textures go in `data/`. Read `reference/engine.md` when a rule below needs its
reason or source. For a model that already ships, read `reference/existing-models.md` first.

## 0. Tools
- `blender` 3.6 or newer (tested on 5.0 from apt and 5.3). Run it as `blender --background -noaudio --python X.py
  2>&1 | grep -E '^\[|Error|Traceback'`, which keeps the scripts' `[tag]` lines and errors and
  drops Blender's startup noise.
  Blender's Python has Pillow only in a distro build (system Python). Check with `blender
  --background --python-expr "import PIL"` before using it in a Blender script, or do image work
  (painting, joining renders) in a plain `python3` step.
- The `iqm` compiler (lsalzman/iqm), as `$IQM`. Look for an installed one first, and use the first
  that exists:
  ```bash
  IQM=$(command -v iqm || ls ~/.local/bin/iqm /usr/local/bin/iqm "$SCRATCH/iqm/iqm" 2>/dev/null | head -1)
  ```
  If there's none, build it in the scratch folder: `git clone --depth 1
  https://github.com/lsalzman/iqm "$SCRATCH/iqm" && make -C "$SCRATCH/iqm"`, and use
  `$SCRATCH/iqm/iqm`. The scratch folder can be cleared, so then **ask the user** whether to install
  it for later sessions with `install -m 755 "$SCRATCH/iqm/iqm" ~/.local/bin/iqm` (on PATH, no
  sudo). Never install it without asking, and never with sudo.

## Showing images to the user
Reading an image shows it to you, not to the user. **Every image they should see goes in your
message as a markdown link with its absolute path**, such as
`[walkie_talkie_preview.png](/tmp/.../scratchpad/walkie_talkie_preview.png)`, one per line, with a
few words on what it shows. The link is clickable in the IDE and opens the image there, and
in a terminal the absolute path can still be opened. Never name an image by its filename alone
or by a folder followed by filenames. View each image yourself before you link it.

## 1. Plan
Work out the following, and ask only about what you can't infer:
1. **Behaviour:** a static prop, an always-looping model (`mapmodel` anim), or a trigger-driven
   one (`trigger on`/`trigger off`).
2. **Size in world units.** A player is **20.4 units tall, with a 4.25 radius**. A one-player
   doorway is about 12 wide and 24 tall. Map grid cubes are 2^gridpower units (8, 16, 32...).
3. **Mounting:** floor, wall or ceiling. This sets the origin (section 2).
4. **Destination:** `data/<pack>/<name>/`, or `data/<pack>/models/<name>/` as `dc` does. Each
   `data/<pack>` is its own git submodule. Don't invent a new top-level `data/` folder. If no pack
   is given, ask.
5. Parts and materials, bones and pivots, actions and their engine bindings, textures, collision,
   and every file to add or change.

Write this to `$SCRATCH/PLAN.md`. **Don't stop here:** go straight on to build it and render the
Blender preview (sections 2 to 4), so the plan reaches review with its preview sheet. Stop early
only for a question the build can't go ahead without (which pack, what it should look like), and
ask it then.

## 2. Rules that fail silently
- **The origin is the entity position.** For a floor prop, put the origin at the base centre with
  the lowest point at z = 0. A wall prop's origin goes on the mounting face, and a ceiling prop's
  at its top. Keep `mdlscale 100` and model at world size. Don't flip axes: the exporter matches
  the engine's Y mirror.
- **Collision is the bind-pose box** (`mdlcollide 1`) and bone animation never moves it.
  - A triggered model drops collision 0.5 s after `trigger on` and gets it back 0.5 s after
    `trigger off`, so time doors to about 0.5 s.
  - An untriggered moving obstacle needs `mdlcollide 0`, or its moving parts kept outside the box.
- **Trigger anims play once for 1000 ms, then hold their last frame.** End `trigger on` in the "on"
  pose and `trigger off` at rest. Untriggered models loop `mapmodel`.
- Bind only names from `animnames[]` (`src/game/game.h`). `open` and `spin` are action names
  inside the .iqm, not engine names.
- **The IQM loader ignores bone scale.**

## 3. Build in headless Blender
Write `$SCRATCH/build_<name>.py`, starting with `bpy.ops.wm.read_factory_settings(use_empty=True)`.
1. Model at world size with the origin as in section 2. Apply scale and rotation to every mesh
   (`transform_apply`). Keep the armature at the world origin, unrotated and unscaled.
2. **Each material becomes one mesh**, named after the material, which `iqm.cfg` skins by name.
   Use short names (`body`, `blades`, `trim`).
3. **UVs match map texel density.** A world texture tiles every `width_px * texscale / 8` units
   (`texscale` comes from the pack's `textures.cfg`, default 1; for example 2048 px at 0.125 tiles
   every 32 units). Box-project, then scale the UVs so 1.0 spans that many units.
4. **Rig (animated models only):** add a `Root` bone at the origin, plus one child bone per moving
   part with its head at the exact pivot. **Point each bone along its rotation axis and key
   rotation about the bone's own Y** (`rotation_euler = (0, angle, 0)`). Mirrored parts need
   opposite signs. Put rigid parts' vertices in a vertex group named after the bone, at weight 1.0,
   with an Armature modifier. Assign the groups *after* booleans or other modifiers that add
   vertices.
5. **Actions:** make one per state (`open`, `close`, `spin`). Key with
   `pose_bone.keyframe_insert(...)` while it's assigned, and set `act.use_fake_user = True`. For
   constant-speed motion, use `set_linear(act)`. For a loop, key the last frame equal to frame 0
   and list it in `loops=` (the exporter drops the duplicate frame).
6. Export:
   ```python
   import sys; sys.path.append("<abs>/.claude/skills/mapmodel/scripts")
   from export_iqe import export_scene_to_iqe, set_linear
   export_scene_to_iqe("$SCRATCH/<name>.iqe", [body_obj, blade_obj], armature_obj,
                       actions=["open", "close", "spin"], fps=30, loops=["spin"])
   # static prop: export_scene_to_iqe("$SCRATCH/<name>.iqe", prop_obj)
   ```
   Read the summary it prints: triangles per material, frames and seconds per anim, bounds and
   warnings. Check the triangles against the budgets, and whether it needs LODs, in
   `reference/engine.md` ("Triangle budgets and LODs").

## 4. Preview in Blender, then wait for review
```bash
blender --background -noaudio --python $SKILL/scripts/render_preview.py -- \
    $SCRATCH/<name>.iqe $SCRATCH/<name>_preview.png --scale 100 2>&1 | grep -E '^\[|Error|Traceback'
```
This tiles the bind pose and the first, middle and last frames of every anim. Each material gets a
colour, and a floor at z=0 and a player-sized cylinder show the scale. Check the pivots and end
poses, that the model rests on the floor at the right size, the material split, and that moving
parts move visibly. `--no-anim` gives a single bind-pose image. `--hide collide` skips meshes that
never render.

**Then stop for review, with the plan and the preview together.** Link `PLAN.md` and the
sheet (see "Showing images to the user"), with the triangle count, size and anim timings from the export summary,
and **wait until they approve them** before section 5. Don't
compile into `data/` or start the engine before then. If a later fix changes the geometry, pivots
or anims, rerender the sheet and get it approved again.

## 5. Compile, texture and configure
`mkdir -p data/<pack>/<name> && iqm data/<pack>/<name>/mesh.iqm $SCRATCH/<name>.iqe`, which
prints `exported:` on success. (Stage under `$SCRATCH/stage/<pack>/<name>` instead, to try the
model before it goes into the pack.)

Reuse existing textures: `find data -path data/maps -prune -o -type f \( -iname '*metal*' -o
-iname '*rust*' \) -print | head -40`. Pick a diffuse texture and its normal map (`_n`, `_nm`,
`_norm`). A flat-colour model can ship small textures in its own folder.
- **Paths:** a plain path is relative to the model's folder. A leading `/` is relative to `data/`
  (`"/dc/textures/metal3/metal3_diff.png"`). Never write `data/...`.
- **The mask is R spec, G glow, B envmap.** A greyscale `_spec` map used as the mask makes the
  whole model glow, so add `mdlglow 0`.
- **Normal maps are OpenGL style, green (+Y) up**, as Red Eclipse inherits from Sauerbraten through
  Tesseract: R is +X to the right of the image, G is +Y up the image, B is out of the surface.
  A DirectX-style map (green down) lights its bumps from the wrong side, so flip its green. Shipped
  maps in `data/` aren't consistent about it, so don't take the convention from one. To make a map
  from a height map `h` (image rows run down): `n = normalize(-s*dh/dx, +s*dh/dy_row, 1)`, written as
  `(n*0.5+0.5)*255`. Blender's Normal Map node is also OpenGL style, so a map renders the same in
  a Blender preview as in game. Faces whose UVs collapse to one point (flat-colour areas of an
  atlas) sample one texel, which must be flat `(128,128,255)`, or the whole face tilts.

```cfg
iqmload mesh.iqm
iqmskin body "/dc/textures/metal3/metal3_diff.png" "/dc/textures/metal3/metal3_spec.png"
iqmbumpmap body "/dc/textures/metal3/metal3_norm.png"      // one per material name; * is every mesh
iqmanim "mapmodel"    "mesh.iqm:spin"  30   // idle loop when not triggered
iqmanim "trigger on"  "mesh.iqm:open"  30   // 1 s or less, ends open
iqmanim "trigger off" "mesh.iqm:close" 30   // 1 s or less, ends closed
mdlscale 100
mdlspec 50
mdlglow 0        // the mask is a greyscale spec map
mdlcollide 1     // triggered models lose collision while on; untriggered movers may need 0
```
The anim file **must** be `mesh.iqm:<action>`. A bare `"open"` is looked up as a file. Static
props have no `iqmanim`.

## 6. Verify
1. `python3 $SKILL/scripts/check_cfg.py data/<pack>/<name>` resolves textures as the engine does
   (**a missing texture never errors in game**), and checks mesh names, anim bindings and LOD
   folders. Add `--extra-root $SCRATCH/stage` for staged models. Fix everything until it reports
   0 problems.
2. See it in the engine with the `/preview` skill's scripts (read its SKILL.md for options):
   `ingame_shots.py` for scale, lighting, textures and trigger timing on a lit map, and
   `model_thumbs.py` for quick thumbnails and **LODs** (name the LOD folder):
   ```bash
   python3 $PSKILL/scripts/ingame_shots.py $SCRATCH/shots -p $SCRATCH/stage "<pack>/<name>" \
       "<pack>/<name>:anim=trigger on+trigger off,gif"
   python3 $PSKILL/scripts/model_thumbs.py $SCRATCH/thumbs -p $SCRATCH/stage "<pack>/<name>/lod1"
   ```
   View the results. Fix and rerun as needed.

## 7. Hand-off
- Report the output paths, texture paths, anim bindings (frames, seconds, loops), bone pivots,
  size in world units and player heights, mounting and which way the front faces, and the
  collision choice and its consequences.
- Tell the mapper to **append** `mapmodel "<pack>/<name>"` to the end of the map's `.cfg` (the
  entity's `type` is the list index, so inserting renumbers every mapmodel), and to link trigger
  anims to a trigger entity.
- Link the preview sheet and the shots (see "Showing images to the user").
- **Leave the files uncommitted.** Ask before creating a branch, committing or pushing, in base
  or in the `data/<pack>` submodule.
