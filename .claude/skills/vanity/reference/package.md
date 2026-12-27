# package.cfg, folders, placement and animation (src/game/game.cpp, src/engine/animmodel.h, skelmodel.h)

## package.cfg (`data/vanities/package.cfg`)
```
vanitytype "tag_headtop"   // one line per zone, in zone order; VANITYMAX is 16, 13 are used
vanitynames = [Head Chest Eyes Crown Forehead Ears Face Back [Left Foot] [Right Foot] [Left Shoulder] [Right Shoulder] [Bottom]]
// mkvanity zone "model path" "Menu name" "tag" cond style [preview offset x y z] [preview yaw pitch roll]
mkvanity  3  "crown"  "Crown"  "tag_headtop"  7  4  [-0.5 0 0]  [330 0 330]
```
- **zone** (0 to 12): one vanity per zone. A player's `playervanity` is a space-separated list of
  model paths, and the first in each zone wins. Zone 0 is the **head**: every player wears one, and
  `head/default` is used if they chose none. The zones are 1 chest, 2 eyes, 3 crown, 4 forehead,
  5 ears, 6 face, 7 back, 8 left foot, 9 right foot, 10 left shoulder, 11 right shoulder and
  12 bottom. Pick the zone by what the item would clash with.
- **tag**: the attach point. It's usually the zone's tag, but any tag works (monocles use
  `tag_eyepiece` in the Eyes zone). **A tag the player lacks means nothing draws, with no error.**
- **cond** bits:
  - `1` hides it on the first-person body (anything in view: hats, glasses, shoulders).
  - `2` throws it off as a projectile when the player loses their head (a headshot), and hides it
    while headless.
  - `4` throws it off when the player is obliterated.
  - With 2 or 4, a `proj/` variant is required. Head items use 7, back items 5, and feet 0 or 4.
  - Nothing else throws it: a suicide (`suicide`, or falling into death material) neither
    obliterates nor beheads, so it never throws a vanity. See "Thrown-off copies" for how the
    `proj/` copy is posed.
- **style** bits choose the **folder** it loads from (`vanityfile()`):

  | style | folder (relative to data/) | used by |
  |---|---|---|
  | 0 | `vanities/<ref>` | most back, feet and shoulder items |
  | 2 (body) | `vanities/<ref>/<male\|female\|janitor>` | `head/default`, rats |
  | 4 (head) | `vanities/<ref>/<head ref>[/<body> when that head has style 2]`, or `vanities/<ref>/janitor` | everything on the head: it must fit each head |
  | 1 (priv) | the above + `/<none\|player\|supporter\|moderator\|administrator\|developer\|founder\|localsupporter\|localmoderator\|localadministrator\|bot>` | `badge` |
  | cond & 6 | the above + `/proj` | the thrown-off copy |

  So a style-4 hat needs a folder (and with cond 7 a `proj/` folder) for **every head vanity**:
  `head/default/male`, `head/default/female`, `head/trooper`, `head/giraffe`, `head/giraffe/cyber`,
  `head/pumpkin` and `jauwn` (list them with `grep '^mkvanity *0 ' data/vanities/package.cfg`).
  **Don't make `janitor` folders for new vanities.** The janitor declares no vanity tags (only
  `tag_weapon`), so it never draws one: assume vanities come only in male and female variants.
  Some shipped vanities have a `janitor` folder anyway; leave those as they are. **A missing folder
  draws nothing, with no error.** `check_vanity.py` lists every folder the engine resolves.
- **Preview offset and orient** (args 7 and 8) only place the item in its **menu thumbnail**
  (`uimodelpreview` translate and yaw/pitch/roll). They don't affect how it's worn. The thumbnail
  is the item **alone**, as the wearer's variant (default male head), framed on its own bounding
  box, so an item built far from its tag needs no offset to be centred. On a model built in
  `tag_headtop`'s frame, **pitch tips it towards the camera** and roll spins it in the picture, so
  a flat item (a ring) needs pitch, or it shows edge-on as a bar.
- Vanities on other players draw only within `vanitymaxdist` (1024 units), except the head.
- **package.cfg has no newline at the end.** Append with `printf '\nmkvanity ...\n' >>`, or the new
  line joins the last comment and is silently ignored.

## Placement
For each vanity the engine builds
`tag frame` x `Rz(mdlyaw) Rx(-mdlroll) Ry(mdlpitch)` x `translate(mdltrans * mdlscale/100)` x `scale(mdlscale/100)`,
in engine space (Y mirrored from Blender and file space; the scripts handle it).
- **On an attached model, mdlroll turns about the tag's X axis and mdlpitch about its Y axis.**
- `mdlscale 100` means one model unit is one world unit: the player's own `mdlscale 130.9` doesn't
  scale its vanities.
- A vanity can override the tag's offset from its bone with `mdlparenttag <tag> tx ty tz rx ry rz`.
- **`tag_waist` has Y up and Z out of the back** (it's on the `hips` bone). A mesh built upright
  like a mapmodel (Z up, base at z=0, so it also works as a prop) needs a pitch of about ±85° to
  sit there. Near ±90° pitch, `mdlyaw` and `mdlroll` turn about almost the same axis, so
  hand-nudging them feels coupled: rerun `variant_offsets.py` on a refitted placement rather than
  editing the angles by hand. Building the mesh in the tag's frame keeps the cfg angles small.
- `variant_offsets.py` can't solve a turn that sits exactly on that singularity (a pure ±90° roll
  with no yaw or pitch) and exits when its check fails. Write exact quarter turns by hand and
  check them with `vanity_fit.py`.

## Thrown-off copies (`proj/`)
With cond 2 or 4 the engine throws the item off as a projectile (`PROJ_VANITY` in
`src/game/projs.cpp`), loading the variant's `proj/` folder as a plain model (no tag):
- It leaves from the zone's tag: the head for zones 0 and 2 to 6, the back for 7, the toes for 8
  and 9, the shoulders for 10 and 11, the waist for 12, and the body centre for 1.
- In flight it tumbles (yaw, pitch and roll change with its velocity). **Once it stops, its pitch and
  roll settle back to 0**, so the `proj/` cfg's own pose is how it lies on the floor.
- It rests on a box half as tall as the posed model, measured from the model's **origin**:
  `updatebb()` in `src/game/projs.cpp` replaces the radius of 1 set in `init()` and ignores the
  box's centre. So **centre the posed model on its origin with `mdltrans`**. If its middle is above
  the origin it hovers by that much, and if below it sinks. Don't reuse the worn copy's offsets.
- **It's drawn as a plain model, so it turns about different axes from a worn one:** mdlpitch about
  X and mdlroll about Y (`initmatrix()` in `src/engine/animmodel.h`). `mdltrans` is applied before
  the turns, along the mesh's own axes, so the centring offset is minus the mesh's bounds centre
  (engine space, `IQM.bounds()` in `iqmlib.py`) for quarter turns. For a tilted pose, use the centre
  of the tilted bounds instead. For example the walkie_talkie
  (upright mesh, screen facing -Y) lies screen up with `mdlpitch 90` and `mdltrans -0.02 0.045 -1.78`.
- Check it in a match with `gibtest 1` (decapitation) or `gibtest 2` (obliteration).
- No `iqmpitch "" 0` here (see SKILL.md): the projectile's pitch has to reach the model.
- Give each `proj/` its `lod1/` like any variant.

## Animation
A vanity has no state of its own: it plays the anim **named like the player's current anim**
(`animnames[]` in `src/game/game.h`), on the player's clock. Bind with `iqmanim`:
- `iqmanim "*" "mesh.iqm:spin" 30` always plays, and loops while the player's anim loops (as idle
  does).
- `wings1` binds `"jump|boost forward|..."` to a flap. `rat` binds `idle` and `crouch`.
- Anims it doesn't bind show the bind pose. **The IQM loader ignores bone scale.**

## Skin that moves under a rigid vanity
A vanity is rigid on its tag's bone, but the skin under it is usually weighted to several bones, so
it slides against the vanity as the player animates. Nothing in the menu shows it: the menu and
`vanity_fit.py` default to idle, where it lines up.
- `iqmanimpart ribs` in `actors/player/player.cfg` splits the skeleton: in a match the weapon's anim
  (the primary anim, `mdl.anim = weaptype[weap].anim + state` in `game.cpp`) drives `ribs`, the
  shoulders, arms and head, and the movement anim (the secondary, `<<ANIM_SECONDARY`) drives
  `spine`, `hips` and legs.
- The back's centre line is about 3/4 `ribs` and up to 1/4 each shoulder from the shoulder blades up,
  and mostly `spine` and `hips` below. Weapon poses move the shoulders unevenly (the gun arm
  forward), so at `tag_wings` the upper back slides sideways against the tag: about +0.2 (pistol,
  plasma: towards the player's right, so from behind a centred item looks left of the spine), 0
  (rifle, zapper, minigun, trident), -0.3 (claw), -0.4 to -0.6 (smg, shotgun, flamer), -0.5 to -0.9
  (eclipse), in the tag's x. No one fixed placement is centred for every weapon.
- It matters for anything that sits **on** the skin along a line or edge the eye can check (plates
  or spikes down the spine, a stripe, a strap). Items that stand off the body (wings, a backpack,
  a sword) or are round hide it. Measure it with `tag_drift.py`, and say so in the plan.
- A vanity can follow it: with one anim part it plays the player's **primary** anim when it binds
  that name (the weapon's: `pistol`, `pistol primary`, `smg reload`... from `animnames[]`), and
  falls back to the secondary (movement: `idle`, `jump`...) when it doesn't, or when the
  secondary's spec has a higher priority (`calcanim()` in `src/engine/animmodel.h`). So a rig with
  one root bone and a held pose per weapon, bound to all of that weapon's names, can shift and tilt
  it by what `tag_drift.py` reports (mean x, and x low/high for the tilt). Unbound weapon states
  fall back to the movement anim, so bind every state of a weapon or the item pops while it
  fires or reloads. The lower back follows the movement anim instead, which the same vanity can't
  correct at the same time, so keep such items above the bottom of the ribs.

## LODs
`mdllodpixels lod1 N` in a variant's cfg loads `<variant>/lod1/iqm.cfg` and draws it once the
vanity is under N pixels wide. Shipped vanities use 128 to 192 for lod1 and about 64 for lod2.
Give **every** variant and every `proj/` its `lod1/`, with one more `../` on each path and its own
`iqmanim` binding to the LOD mesh's copy of the actions. Put the LOD meshes beside `mesh.iqm`
(`lod1.iqm`), built in the same script with fewer segments and the same rig, actions and UVs.
Previews never switch LOD, so a LOD only shows in a match, or by naming its folder.

### Triangle budget
Every player in view draws their vanities, and shadows draw them one LOD simpler again
(`lodmodelshadow`, default 1, `loadbestlod()` in `src/engine/rendermodel.cpp`).
- Shipped vanities without a LOD are 12 to about 1000 triangles (median about 230). Those with LODs:
  candycane 1312/616, skateboard 1950/496/286, pimp_hat 2118/1060/464. The player is 5006, with
  lod1 800 at 191 pixels and lod2 100 at 48.
- Under about 500 needs no LOD. Keep the base under about 2000.
- Past about 500, add `lod1` at about half the triangles, `mdllodpixels lod1` 128 to 192.
- Past about 1000, add `lod2` at about a quarter, at about 64. Keep it near the player's own lod2
  (100), so a distant player isn't mostly hat.
- Mapmodel budgets and the hard vertex limit are in the mapmodel skill's `reference/engine.md`.
