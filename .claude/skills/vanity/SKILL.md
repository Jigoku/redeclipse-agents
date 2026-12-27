---
name: vanity
description: Builds, fits, animates and fixes Red Eclipse vanities (hats, glasses, backpacks and other items players wear) in data/vanities, with every per-head and per-body variant. Use whenever asked to create, fit, adjust or debug a vanity.
---

# Red Eclipse vanity pipeline (Blender -> IQE -> IQM, attached to a player tag)

A vanity is a model the engine **attaches to a tag on the player model** (a named frame on a bone,
declared with `iqmtag` in `data/actors/player/player.cfg`). Its own iqm.cfg places it in that tag's
frame.

Work from the root of a redeclipse-base clone. `$VSKILL` is `.claude/skills/vanity`, `$MSKILL` is
`.claude/skills/mapmodel` and `$PSKILL` is `.claude/skills/preview` (use absolute paths inside
Blender). `$SCRATCH` is the scratch folder. Every script prints its options with `-h`.
Read these when the task needs them:
- `reference/package.md`: package.cfg zones, cond and style bits, the folder each variant loads
  from, placement maths, anim binding and LODs. Read it before writing an `mkvanity` line or
  variant folders.
- `reference/colour.md`: player, team and weapon tints, glow and envmap, and animated composite
  skins. Read it for anything coloured, glowing or animated.
- `$MSKILL/SKILL.md` section 3: rigging and actions, for an animated vanity.

## Showing images to the user
Reading an image shows it to you, not to the user. **Every image they should see goes in your
message as a markdown link with its absolute path**, such as
`[walkie_talkie_preview.png](/tmp/.../scratchpad/walkie_talkie_preview.png)`, one per line, with a
few words on what it shows. The link is clickable in the IDE and opens the image there, and
in a terminal the absolute path can still be opened. Never name an image by its filename alone
or by a folder followed by filenames. View each image yourself before you link it.

## 0. Tools
`blender` 3.6+ (run it as `blender --background -noaudio --python X.py 2>&1 | grep -E
'^\[|Error|Traceback'`), the `iqm` compiler as `$IQM` (look for an installed one first, and build or
install it only as `$MSKILL/SKILL.md` section 0 shows), Python 3 and Pillow. The engine previews need a built
client (`src/redeclipse_linux`). They load no map and take 5 to 30 s, headless.

## 1. Plan
Work out the following, and ask only about what you can't infer:
- **What** it is.
- **Zone and tag.** Pick the zone by what the item would clash with.
- **cond:** is it hidden in first person, and thrown off on a headshot or obliteration?
- **style:** anything on the head is style 4 and must fit every head. Use style 2 if male and
  female differ a lot, and style 1 only for privilege badges. An item that should touch the body
  (on the hips, the chest) usually needs style 2: the female hips are about 0.27 wider at the
  belt, so one placement leaves a gap on the male. Variants are **male and female only**: don't
  make `janitor` folders, since the janitor draws no vanities.
- **Animation:** is it animated, and on which player anims? For an item that lies on the back or
  chest along a line, how it follows the weapon poses (`tag_drift.py`): per-weapon corrective
  poses, a compromise offset, or keeping it off the body.
- **Colour:** fixed, tinted by the body, accent, team or weapon colour, or patterned like the
  wearer's body (their mixer), and does it glow?
- **The variant folders, files and `mkvanity` line.** The folder is `data/vanities/<name>`
  (lowercase, no spaces), so check the name isn't taken.

Write this to `$SCRATCH/PLAN.md`. **Don't stop here:** go straight on to design the model (section
2), so the plan reaches review with its mesh preview. Stop early only for a question the design
can't go ahead without (which zone, what it should look like), and ask it then.

The work has **two reviews**, and placement waits for the first:
1. **Design** (section 2): the plan, and the model on its own with its textures. It settles what it
   is, how it looks, its size, its triangles and its colours.
2. **Placement and fit** (sections 4 to 6): where it sits on the body and on each head, in idle and
   in motion.

## 2. Design and preview the model, then wait for review
Build the model on its own, at true size, before working out where it goes on the body.
- Build it in **its own frame**: Z up, its front facing -Y, and the origin at the point that will
  sit against the body (the base of a hat, the back of a belt clip). Make the build script a
  function or a block that only builds it, so placement (section 5) can later reuse it unchanged
  and only add a matrix and `bake_to_tag`.
- Size it against the player: about 21.8 units tall, so 1 unit is about 8 cm. A head is about 2.6
  wide and 4 tall, and the hips are about 5.5 across. Items read better a little larger than real.
- Paint its textures (diffuse, a mask for spec, glow and tint areas: `reference/colour.md`, and a
  normal map for surface detail, OpenGL style with green up) and lay out the UVs now, because the
  preview shows them. Detail needs real UVs over the faces it covers: a face whose UVs collapse to
  one point shows none.
- Keep triangles down (section 5 has the budgets), and build any LODs with the same script.
- Export it with `export_scene_to_iqe` as in section 5 (no reference body, no bake) and render it:
```bash
blender --background -noaudio --python $MSKILL/scripts/render_preview.py -- \
    $SCRATCH/<name>.iqe $SCRATCH/<name>_preview.png --scale 100 --close --no-anim 2>&1 | grep -E '^\[|Error|Traceback'
```
Drop `--no-anim` for an animated vanity, so the sheet shows its actions. Render each LOD's `.iqe`
too. Look at the silhouette, the bevels and thickness, the material split, the textures and the
LOD's shape. View the painted textures as images too.

**Then stop for the design review.** Link `PLAN.md`, the mesh preview sheet (and each LOD's) and
the textures (see "Showing images to the user"), with the triangle counts and the size in units. **Wait
until they approve the design** before section 4. Don't measure the body for placement, bake to a
tag, stage variant folders or run `vanity_fit.py` before then. If they ask for changes, rebuild,
rerender and ask again.

## 3. Rules that fail silently
- **A tag the player lacks, or a variant folder that's missing, draws nothing.** A style-4 item
  needs a folder for every head vanity (and a `proj/` copy when cond has 2 or 4). Check with
  `check_vanity.py`.
- **package.cfg has no newline at the end.** Append with `printf '\nmkvanity ...\n' >>`.
- A vanity plays the anim **named like the player's current anim**. `iqmanim "*"` always plays.
  **The IQM loader ignores bone scale.**
- **On an attached model, mdlroll turns about the tag's X axis and mdlpitch about its Y axis.**
  `mdlscale 100` is world units: the player's own scale doesn't apply.
- **A vanity with no skeleton turns with the aim.** Every model part turns by the player's whole
  aim pitch about its tag unless it has bones (`disablepitch()` in `src/engine/skelmodel.h`), while
  the player bends only at `spine`, `ribs`, the arms and the head (`iqmpitch` in
  `actors/player/player.cfg`). So a static item on `tag_waist` or the feet swings off the body as
  the player looks up and down. Put `iqmpitch "" 0` straight after `iqmload` in every worn cfg of
  such an item (each variant and its LODs), and check any vanity with `aimpitch=60` and `-60` in
  `vanity_shots.py`. **Leave it out of `proj/` cfgs:** a thrown-off copy is drawn with the
  projectile's own pitch, and `iqmpitch "" 0` would stop it pitching as it tumbles. The shipped plunger lacks it.
- **The skin slides under a rigid vanity in a match.** It's rigid on its tag's bone, but weapon
  poses drag the back and chest sideways by up to 0.6 units against it, while the menu's idle pose
  shows it lined up. Run `tag_drift.py` on anything that sits on the skin along a line (spine
  plates, stripes, straps): `reference/package.md`, "Skin that moves under a rigid vanity".
- `data/vanities` is **its own git submodule**.

## 4. Tags on the player
```bash
python3 $VSKILL/scripts/player_tags.py --tag tag_headtop --obj $SCRATCH/male.obj --json $SCRATCH/male.json
```
This prints each tag's origin and axes in Blender space at idle frame 0, which is what the menu
and an idle player show. The player stands on z=0 facing **-Y**, about 21.8 units tall, and **+X
is the player's left**. Male and female share the skeleton. `--obj` writes the posed body and
`<stem>_head.obj`, the head it wears (`--head REF`). The body is the headless one the game draws. Never fit
to `actors/player/male` or `female` themselves: their built-in head isn't in the game.

| tag | where (idle) |
|---|---|
| `tag_head` / `tag_headtop` | centre of the head, z≈20. Heads attach to tag_head. Headtop is +Z up, +Y forward, +X the player's right |
| `tag_glasses` / `tag_eyewear` / `tag_eyepiece` | the eyes, z≈19.4 |
| `tag_moustache` | the mouth, z≈18.4 |
| `tag_badge` / `tag_chest` | the chest front, z≈17 |
| `tag_wings` / `tag_back` | between the shoulder blades (tag_back is tilted for slung items) |
| `tag_lshoulder` / `tag_rshoulder` | z≈16.5, x≈±2 |
| `tag_waist` | the back of the hips, z≈8.4 |
| `tag_ltoe` / `tag_rtoe` | the feet |

Always read the real axes from the script. They're tilted, and the hands and feet move with every
anim.

## 5. Place the approved model in Blender
Reuse the approved build unchanged, then position it on the body as it stands (or build straight in
the tag's frame) and bake it to the tag:
```python
import sys
sys.path += ["<abs>/.claude/skills/vanity/scripts", "<abs>/.claude/skills/mapmodel/scripts"]
from vanity_bake import import_reference, bake_to_tag
from export_iqe import export_scene_to_iqe, set_linear
bpy.ops.wm.read_factory_settings(use_empty=True)
ref = import_reference("$SCRATCH/male.obj", "$SCRATCH/male.json", "tag_headtop")  # model in the tag's frame
# or model on the body as it stands, then: bake_to_tag([objs...], "$SCRATCH/male.json", "tag_headtop")
export_scene_to_iqe("$SCRATCH/<name>.iqe", [objs...], rig_or_None, actions=[...], fps=30, loops=[...])
```
- Place it at true size against the reference. Building in the tag's frame means `mdlscale 100`, no `mdltrans`/`mdlyaw`/`mdlroll`, and rig bones that line up
  with the tag axes. Don't pass the reference objects to the exporter.
- Leave a gap of about 0.05 to 0.1 over the surface, because the body deforms as it animates.
- Each material becomes one mesh. Rigging follows the mapmodel skill. Ignore the exporter's
  "lowest point is not z=0" note, which is for floor props.
- Keep triangles down, because every player in view draws it: aim under about 2000, with LODs
  past about 500 (budgets in `reference/package.md`, "Triangle budget").
- **One mesh, placed per variant in its cfg.** Put `mesh.iqm` (and `lod1.iqm`) and the textures at
  `vanities/<name>/`, and have every variant's cfg load them with `../`. Never ship two copies of
  the same model, even placed differently: bake one placement (the default male's) into the mesh,
  and place the other variants with `mdltrans`, `mdlyaw`, `mdlpitch` and `mdlroll` in their own
  cfg. Fit each variant in Blender as usual, export that placement as a throwaway `.iqe` from the
  same build, and let `python3 $VSKILL/scripts/variant_offsets.py mesh.iqe that.iqe` print the
  four lines (it checks them through the engine's composition). Only a variant whose shape differs
  gets its own mesh. Compile with `$IQM $SCRATCH/stage/vanities/<name>/mesh.iqm $SCRATCH/<name>.iqe`.

## 6. Stage, configure and fit in Blender, then wait for review
Stage outside the submodule until it's right: `$SCRATCH/stage/vanities/<name>/...`, plus a copy of
`package.cfg` with your `mkvanity` line appended. Every script takes `-p $SCRATCH/stage` and
prefers the staged files. Copy the cfg settings of a similar shipped vanity:
```cfg
iqmload ../../../mesh.iqm                     // relative to this variant's folder
iqmskin * "../../../diff.png" "../../../mask.png" 0.9 0.2
iqmbumpmap * "../../../norm.png"
iqmanim "*" "../../../mesh.iqm:spin" 30        // only if animated
mdlscale 100
mdltrans 0 0 0                                 // per-variant nudges go here
mdlmaterial 1 2 3 0.5                          // which player colours tint it; 0 for none (left out, it takes the body colour)
mdlcolor -1
mdllodpixels lod1 128
```
Texture paths: a plain path is relative to this cfg's folder, and `/vanities/...` is relative to
`data/`. The mask is R spec, G glow, B envmap. The normal map is OpenGL style, green (+Y) up
(`$MSKILL/SKILL.md` section 5 says how to make one). Each `proj/iqm.cfg` loads the same files with one
more `../` on each path, but poses the item for the floor, not the tag (`reference/package.md`,
"Thrown-off copies").

**Fit each variant on its body and head** (fast, without the game):
```bash
python3 $VSKILL/scripts/vanity_fit.py vanities/<name>/head/default/female $SCRATCH/fit.png -p $SCRATCH/stage \
    [--head head/trooper] [--anim "run forward" --frame 6]
```
This renders front, left, back and top views (body grey, head blue, vanity orange), and prints the
placed bounds and the height above the tag. Look for clipping, floating and which way it faces.
**Look for slack too, flat from the side, front and back: an item that is too big never clips.** Heads
narrow towards the top, so a straight-sided hat stands off them all round. Aim for the smallest that covers the head.
Fix it per variant with `mdltrans`, `mdlyaw`, `mdlpitch`, `mdlroll` and `mdlscale` in that variant's cfg, not a new mesh (`variant_offsets.py` turns a fitted placement into those lines). Other heads differ a lot
(`head/trooper` and `head/giraffe` are larger). Check animated poses too: `jump`, `run forward`,
`crouch` and `power slide`. For an item on the skin, run
`python3 $VSKILL/scripts/tag_drift.py vanities/<name> -p $SCRATCH/stage` and put its table in the review.

The fit sheet draws the vanity in flat orange at body scale, too small to judge its shape: that
was the design review's job (section 2).

**Then stop for the placement review, with everything from Blender at once.** Link each
variant's fit sheet and the animated poses you checked (and the `tag_drift.py` table,
if any), with any placement changes to `PLAN.md` and the staged files. **Wait until they approve
them** before section 7. Don't write into `data/vanities` or `package.cfg`, or run
`vanity_shots.py`, `vanity_thumbs.py` or anything else that opens the game, before then. If a later
fix changes the mesh, rerender its preview and get the design approved again (section 2) before
refitting. If it changes a variant's placement, rerender the fit sheets and get them approved again.

## 7. Verify
1. `python3 $VSKILL/scripts/check_vanity.py <name> -p $SCRATCH/stage` checks the package.cfg entry,
   every folder the engine resolves, and each cfg and its LODs (textures, meshes, anims). Fix it
   until it reports 0 problems. It opens no game, so it's also fine before the review. `--all`
   audits the whole pack, which already lacks some head variants (pumpkin, jauwn), so report those
   rather than fix them unless asked. Its output is long, so pipe it through `tail -1`, or
   `grep <name>`.
2. **See it in the engine** through the game's player preview. View its `grid.png` first (every
   shot, captioned), then open only the single shots and GIFs that need a closer look:
   ```bash
   python3 $VSKILL/scripts/vanity_shots.py $SCRATCH/shots -p $SCRATCH/stage \
       "<name>" "<name>:body=female,yaw=90" "head/trooper+<name>:yaw=200" "<name>:gif,dur=2000,frames=20"
   ```
   The camera centres on the zone's tag, so an item far from it falls out of frame: `tag_waist`
   sits behind the hips, and an item on the hip needs `up=`, a larger `dist=` (about 20) and a
   `yaw=` facing it (90 is the player's left side). Try a few yaws in one run.
   This catches textures, masks, glow, tints and lighting, which the fit can't. Shoot
   `aim=full,yaw=90,aimpitch=60` and `aimpitch=-60` too: the fit and the menu never aim. For a team-tinted
   item, shoot `team=0`, `1` and `2`. For one that inherits the wearer's pattern (`mdlmixer 2`),
   shoot a few patterns with `mixer=` (tiger, bands, zebra, and `split` with each team). A composite skin needs a GIF of 20 frames or more. The
   preview's light is flat, and bloom in game makes glow brighter.
3. **Set the menu thumbnail** (mkvanity's preview offset and orient). Compare candidates with
   shipped items of the same zone, and put the best in the mkvanity line:
   ```bash
   python3 $VSKILL/scripts/vanity_thumbs.py $SCRATCH/thumbs -p $SCRATCH/stage \
       <name> "<name>:0 0 0:0 -30 0:p-30" crown cat_ears "vanities/<name>/head/default/male/lod1"
   ```
   A flat item needs pitch, or it shows edge-on. Naming a LOD folder is the only way to see a LOD.

## 8. Fixing or animating an existing vanity
- Find every folder first with `check_vanity.py <ref>`. A cfg change applies to one head or body.
  A mesh change applies to every variant that loads it.
- If the mesh changes, preview it on its own first and wait for the design review (section 2).
- Refit each variant with `vanity_fit.py`. Change only that variant's offsets, and keep `proj/` in
  step with its files (its floor pose stays its own). Show the refit sheets and wait for approval before the engine shots, as in section 6.
- To animate it, rebuild the mesh with a rig (convert the existing geometry as
  `$MSKILL/reference/existing-models.md` does for OBJs, or rebuild it), then bind `iqmanim` in
  **every** variant cfg.

## 9. Hand-off
- Report the files added under `data/vanities/` and the `mkvanity` line.
- Report the zone, tag, cond and style, and what they mean for players.
- Report every variant and any per-variant offsets, and note any heads it deliberately doesn't
  support.
- Report the texture paths, the tint slots and how it looks in free-for-all and team games, the
  anim bindings, and the size.
- Link the mesh preview, the fit sheets, the shots and the menu thumbnail (see "Showing images to
  the user").
- **Leave the files uncommitted.** Ask before creating a branch, committing or pushing, in base
  or in the `data/vanities` submodule.
- To change an open pull request's description, `gh pr edit --body-file` can fail on
  redeclipse repos with a GraphQL error about Projects (classic) being deprecated. Use the REST API
  instead: `gh api -X PATCH repos/<owner>/<repo>/pulls/<n> -F body=@<file>`.
