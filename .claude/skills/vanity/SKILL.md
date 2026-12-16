---
name: vanity
description: Builds, fits, animates and fixes Red Eclipse vanities (hats, glasses, backpacks and other items players wear) in data/vanities, with every per-head and per-body variant. Use whenever asked to create, fit, adjust or debug a vanity.
---

# Red Eclipse vanity pipeline (Blender -> IQE -> IQM, attached to a player tag)

A vanity is a model the engine **attaches to a tag on the player model** (a named frame on a
bone, declared with `iqmtag` in `data/actors/player/player.cfg`). Its own iqm.cfg places it in that
tag's frame. Everything below was checked against `src/game/game.cpp`, `src/engine/animmodel.h` and
`skelmodel.h`, and the scripts' maths was verified against the engine's renders.

Scripts are in `.claude/skills/vanity/scripts/` (`$VSKILL` below). Building and exporting reuse the
**mapmodel skill**: `.claude/skills/mapmodel/scripts/export_iqe.py` (Blender to IQE) and
`check_cfg.py` (texture and anim checks). Read its SKILL.md sections 0 and 3 for the tools (`blender`,
the `iqm` compiler), materials, UVs, rigging and actions. Run every script from the root of the
redeclipse-base clone. Write build scripts, IQEs, previews and staging folders to a scratch
directory (`$SCRATCH`). Only finished `.iqm`/`.cfg`/textures go into `data/vanities/`, which is
**its own git submodule**: commit there, not in base.

## 0. Tools
As the mapmodel skill describes: `blender` (3.6+), `iqm` (build from lsalzman/iqm into `$SCRATCH` if it
is missing), Python 3 and Pillow. You need a built client (`src/redeclipse_linux`) for
`vanity_shots.py` and `vanity_thumbs.py`. They run through the **preview skill**
(`.claude/skills/preview`: its `engine_preview.py` launcher and `model_thumbs.py`), which loads no
map, so a run is 5 to 30 s, a full-screen game window, mostly the shots themselves.

## 1. How the engine finds and wears a vanity

**package.cfg** (`data/vanities/package.cfg`) declares everything:
```
vanitytype "tag_headtop"   // one line per zone, in zone order; VANITYMAX is 16, 13 are used
vanitynames = [Head Chest Eyes Crown Forehead Ears Face Back [Left Foot] [Right Foot] [Left Shoulder] [Right Shoulder] [Bottom]]
// mkvanity zone "model path" "Menu name" "tag" cond style [preview offset x y z] [preview yaw pitch roll]
mkvanity  3  "crown"  "Crown"  "tag_headtop"  7  4  [-0.5 0 0]  [330 0 330]
```
- **zone** (0-12): one vanity per zone. A player's `playervanity` is a space-separated list of model
  paths, and the first one in each zone wins. Zone 0 is the **head**: every player wears one, and
  `head/default` is used if they chose none. Zone 1 is chest, 2 eyes, 3 crown, 4 forehead, 5 ears,
  6 face, 7 back, 8 left foot, 9 right foot, 10 left shoulder, 11 right shoulder, 12 bottom.
  Pick the zone by what the item would clash with.
- **tag**: the attach point. Usually the zone's tag, but any tag works (monocles use
  `tag_eyepiece` in the Eyes zone). **A tag the player lacks means nothing draws, with no error.**
- **cond** bits: `1` hidden on the first-person body (anything that would sit in view: hats,
  glasses, shoulders); `2` thrown off as a projectile when the player loses their head (headshot),
  and hidden while headless; `4` thrown off when obliterated. With 2 or 4, a `proj/` variant is
  required (below). Head items use 7. Back items use 5. Feet use 0 or 4.
- **style** bits choose the **folder** the model is loaded from (`vanityfile()`):

  | style | folder (relative to data/) | used by |
  |---|---|---|
  | 0 | `vanities/<ref>` | most back, feet and shoulder items |
  | 2 (body) | `vanities/<ref>/<male\|female\|janitor>` | `head/default`, rats |
  | 4 (head) | `vanities/<ref>/<head ref>[/<body> when that head has style 2]`, or `vanities/<ref>/janitor` | everything on the head: it must fit each head |
  | 1 (priv) | the above + `/<none\|player\|supporter\|moderator\|administrator\|developer\|founder\|localsupporter\|localmoderator\|localadministrator\|bot>` | `badge` |
  | cond & 6 | the above + `/proj` | the thrown-off copy |

  So a style-4 hat needs a folder (and, with cond 7, a `proj/` folder) for **every head vanity**:
  `head/default/male`, `head/default/female`, `head/trooper`, `head/giraffe`, `head/giraffe/cyber`,
  `head/pumpkin`, `jauwn` (list them with `grep '^mkvanity *0 ' data/vanities/package.cfg`). It also
  needs one for `janitor`, which never draws because the janitor declares no vanity tags (only
  `tag_weapon`); existing vanities ship one anyway, to keep the preload quiet. **A missing folder
  draws nothing, with no error.** `check_vanity.py` lists every folder the engine resolves.
- **Preview offset/orient** (args 7 and 8) only place the item in its **menu thumbnail**
  (`uimodelpreview` translate and yaw/pitch/roll). They don't affect how it's worn. The thumbnail
  is the item **alone**, the wearer's variant (default male head), framed on its own bounding box,
  so an item built far from its tag needs no offset to be centred. What the angles do depends on
  the model's axes: on one built in `tag_headtop`'s frame, **pitch tips it towards the camera** and
  roll spins it in the picture, so a flat item (a ring) needs pitch, or it shows edge-on as a bar.
  Set them with `vanity_thumbs.py` (section 6), next to shipped items of the same zone.
- Vanities on other players draw only within `vanitymaxdist` (1024 units), except the head.
- **package.cfg has no newline at the end.** Append with `printf '\nmkvanity ...\n' >>`, or the
  new line joins the last comment and is silently ignored.

**Placement.** The engine builds, for each vanity:
`tag frame` x `Rz(mdlyaw) Rx(-mdlroll) Ry(mdlpitch)` x `translate(mdltrans * mdlscale/100)` x `scale(mdlscale/100)`,
in engine space (Y mirrored from Blender/file space; the scripts handle it). Note that **on an
attached model, mdlroll turns about the tag's X axis and mdlpitch about its Y axis**. `mdlscale 100`
means one model unit is one world unit: the player's own `mdlscale 130.9` does not scale its
vanities. A vanity can also override the tag's offset from its bone with
`mdlparenttag <tag> tx ty tz rx ry rz`.

**Animation.** A vanity has no state of its own: it plays the anim **named like the player's
current anim** (`animnames[]` in `src/game/game.h`), on the player's clock. Bind with `iqmanim`:
`iqmanim "*" "mesh.iqm:spin" 30` always plays (and loops while the player's anim loops, as idle
does). `wings1` binds `"jump|boost forward|..."` to a flap. `rat` binds `idle` and `crouch`. Anims
it doesn't bind show the bind pose. **The IQM loader ignores bone scale.**

## 2. Tags on the player (male and female share the skeleton)
```bash
python3 $VSKILL/scripts/player_tags.py [--body female] [--tag tag_headtop tag_back] [--anim idle|bind] \
    [--obj $SCRATCH/male.obj --json $SCRATCH/male.json]
```
This prints each tag's origin and axes in Blender space, posed at idle frame 0 (what the menu and
an idle player show). The player stands on z=0 facing **-Y**, about 21.8 units tall, and **+X is
the player's left**. The tags in use:

| tag | on | where (idle) | axes (roughly) |
|---|---|---|---|
| `tag_head` | head | centre of the head, z≈20 | the head bone's own frame: heads attach here |
| `tag_headtop` | head | same origin as tag_head | +Z up, +Y forward, +X player's right |
| `tag_glasses` / `tag_eyewear` / `tag_eyepiece` | head | at the eyes, z≈19.4 | see the script |
| `tag_moustache` | head | the mouth, z≈18.4 | like headtop |
| `tag_badge` / `tag_chest` | ribs | the chest front, z≈17 | see the script |
| `tag_wings` / `tag_back` | ribs | between the shoulder blades | tag_back is tilted for slung items |
| `tag_lshoulder` / `tag_rshoulder` | shoulders | z≈16.5, x≈±2 | |
| `tag_waist` | hips | back of the hips, z≈8.4 | |
| `tag_ltoe` / `tag_rtoe` | toes | at the feet | |

Always read the real axes from the script: they are tilted, and the hands and feet move with every
anim. `--obj` writes the posed body plus `<stem>_head.obj`, the head it wears (`--head REF`,
default `head/default`). The body mesh's own head is hidden under the head vanity in game.

## 3. Pin down the request
Infer or ask: **what** it is; **zone and tag**; **cond** (hide in first person? thrown off?);
**style** (anything on the head is style 4 and must fit every head; style 2 if male and female
differ a lot; style 1 only for privilege badges); **animated or not**, and on which player anims;
**colour**: fixed, or tinted by the player's body, accent, team or weapon colour (section 5), and
whether it glows.
The folder is `data/vanities/<name>` (lowercase, no spaces). Check that the name isn't taken.

## 4. Build in Blender, in place
```python
import sys
sys.path += ["<abs>/.claude/skills/vanity/scripts", "<abs>/.claude/skills/mapmodel/scripts"]
from vanity_bake import import_reference, bake_to_tag
from export_iqe import export_scene_to_iqe, set_linear
bpy.ops.wm.read_factory_settings(use_empty=True)
# model directly in the tag's frame (the origin is the tag; the body and head come in moved to fit):
ref = import_reference("$SCRATCH/male.obj", "$SCRATCH/male.json", "tag_headtop")
# ...or model on the body as it stands, then: bake_to_tag([objs...], "$SCRATCH/male.json", "tag_headtop")
...
export_scene_to_iqe("$SCRATCH/<name>.iqe", [objs...], rig_or_None, actions=[...], fps=30, loops=[...])
```
- Model at true size against the reference (a head is about 2.6 wide and 4 tall). Building in the
  tag's frame means `mdlscale 100` with no `mdltrans`/`mdlyaw`/`mdlroll`, and rig bones line up with
  the tag axes. Don't pass the reference objects to the exporter.
- Leave a small gap (about 0.05 to 0.1) over the surface. The body deforms as it animates, so test
  the fit on more than idle (section 5).
- Rigging and actions follow the mapmodel skill (a `Root` bone at the origin, one bone per part,
  rotation about the bone's own Y, `set_linear` and `loops=` for spins). The exporter's "lowest point
  is not z=0" note is for floor props: ignore it.
- Shared mesh, shared textures: put `mesh.iqm` and textures at `vanities/<name>/`, and let each
  variant's cfg reference them with `../` (as `crown/head/default/male/iqm.cfg` uses `../../../crown.iqm`).
  Then compile: `iqm $SCRATCH/stage/vanities/<name>/mesh.iqm $SCRATCH/<name>.iqe`.
- Keep the triangle count down: every player in view draws it. A smooth ring is fine at 48 x 8
  segments (768 tris). **LODs**: `mdllodpixels lod1 N` in a variant's cfg loads `<variant>/lod1/iqm.cfg`
  (named relative to the variant's folder) and draws it once the vanity is under N pixels wide.
  Shipped vanities use 128 to 192 for lod1 and about 64 for lod2. Give **every** variant and every
  `proj/` its `lod1/` (one more `../` on each path, and its own `iqmanim` binding to the LOD mesh's
  copy of the actions), and put the LOD meshes beside `mesh.iqm` (`lod1.iqm`). Build them in the same
  script with fewer segments, the same rig, actions and UVs.

## 5. Stage, configure, fit
Stage outside the submodule until it's right: `$SCRATCH/stage/vanities/<name>/...` plus a copy of
`package.cfg` with your `mkvanity` line appended. Every script takes `-p $SCRATCH/stage` and
prefers the staged files.

A cfg, following the pack's conventions (copy the settings of a similar vanity):
```cfg
iqmload ../../../mesh.iqm                     // relative to this variant's folder
iqmskin * "../../../diff.png" "../../../mask.png" 0.9 0.2
iqmbumpmap * "../../../norm.png"
iqmenvmap * skyboxes/skylump
iqmanim "*" "../../../mesh.iqm:spin" 30        // only if animated
mdlscale 100
mdltrans 0 0 0                                 // per-variant nudges go here
mdlmaterial 1 2 3 0.5                          // which player colours tint it, as similar vanities do
mdlcolor -1
```
Textures: the mapmodel skill's path rules hold. A plain path is relative to this cfg's folder, and
`/vanities/...` is relative to `data/`. Mask channels are R spec, G glow, B envmap. Every `proj/iqm.cfg`
is the same file with one more `../` on each path.

**Colour: player, team and weapon tints** (`getplayermaterials` in `src/game/game.cpp`, the model
fragment shader in `config/glsl/model.cfg`). Every player carries four colour slots, which its
vanities share:

| slot | colour | in free-for-all | in team games |
|---|---|---|---|
| 1 | body (the player's chosen colour) | that colour | that colour |
| 2 | accent (their second colour) | that colour | that colour |
| 3 | team | neutral **mid grey, 0x808080** (`teamneutralcolour`) | alpha 0x3030F0, omega 0xF03030 |
| 4 | the weapon held (its colour, dimmed as the clip empties) | | |
| 0 | none: white, so the texture shows as it is | | |

(Players can remap slots 1 to 3 with their `playertone*` settings, and prize and hacked players
pulse in place of them, so treat these as the defaults.) `mdlmaterial a b c split` picks up to three
slots, and the **mask's alpha** chooses between them per pixel: the "palette" areas. The texture
(`diff`/`skin`) is **multiplied** by the chosen colour, so paint palette areas pale or white:
- `mdlmaterial a` or `mdlmaterial a b` (split 0): alpha 255 takes slot a, alpha 0 slot b, with a smooth
  blend between them. With no mask, or mask alpha 255 everywhere, the whole item takes slot a.
- `mdlmaterial a b c 0.5` (the body-style split): alpha 255 takes a, alpha 128 takes c, alpha 0 takes b.
- `mdlmaterial 0` (or leaving it out): no tint.
- The glow (mask G) is the tinted colour times the glow scale, so a glowing palette area glows in
  that colour. `mdlglow percent max pulse` scales and pulses it (`pulse` in cycles per second:
  0.5 is one cycle in 2 s). Where mask G is full, 100% or more is fully emissive, unlit.
- An envmap (mask B with `iqmenvmap`) mixes the sky's reflection into the colour **before** the glow,
  which greys a glowing tint out. Leave B at 0 on anything that should glow a clean colour.
- `mdlcolor -1` takes the instance's colour (the preview tint): the usual setting. `mdlcolor r g b`
  multiplies the whole skin by a fixed colour in its place (the alpha, fading, is still the
  instance's). Like the slots, it is multiplied in, so it tints a greyscale skin and the glow too.

There is no condition on game mode: the same cfg draws in every game. **Team colour with its own
look in free-for-all** works because neutral is grey: paint the palette area in the free-for-all
colour and use slot 3. Grey (0.5) times the texture gives a darker copy of it (raise the glow or the
texture's brightness to make up), and a saturated team colour times a pale texture still reads as the
team's colour. A strongly saturated texture spoils the team colours (gold times blue is muddy), so
keep it pale: the halo (`examples/halo` in redeclipse-agents) is a greyscale skin times
`mdlcolor 1 0.8 0.42` times `mdlmaterial 3`: gold in free-for-all, blue and red for the teams. Check
with `team=` in `vanity_shots.py` (section 6).

**Animated skins: composites.** A skin can be a texture the engine draws every frame from a UI
shader, named `"<comp:DELAY,SIZE,BPP>NAME [ARGS]"` (`UI::composite` in `src/engine/ui.cpp`), in
`iqmskin` like any texture (the plasma rifle's screen and the RGB keyboard vanity use them):
- NAME is a `newui NAME $SURFACE_COMPOSITE` in `config/comp/*.cfg`: `caustic` (flowing energy lines
  over a 0.5 base, tiles seamlessly), `electric` (crackling bolts from a centre, round, doesn't tile),
  `fire`, `bubble`, `noise`, `clouds`/`cloudlayer`, `plasmascr`, `rainbow` (recolours a texture),
  `distort*` (warps one) and more. Read the file for what it draws and its `localargs` defaults.
- DELAY: ms between redraws (1 for every frame, held to `compositemindelay`, 16 ms; negative is a
  fixed rate). SIZE: 0 or more multiplies `compositesize`, negative is pixels (`-256`). BPP: 1 R,
  2 RG, 3 RGB, 4 RGBA (default).
- **Most composites write luminance to R and alpha to G** (`fragcolor.rg = ...`: caustic, electric,
  fire, bubble): give them **BPP 2**, which samples as grey with alpha (an RG texture swizzles to
  r, r, r, g). At the default RGBA they come out red and green.
- ARGS is cubescript run before it draws, to set its args: `[params2 = 0.9; params4 = 0.006]`
  (for `localargs params [...]`, `params1`..`params4`). Equal names share one texture.
- A greyscale composite gets its colour from `mdlcolor` and `mdlmaterial`, and the mask still sets
  spec, glow and the palette areas. Its UVs are the mesh's: repeat them along long thin parts
  (scale U in Blender) so a tiling pattern isn't stretched. The halo uses
  `"<comp:1,-256,2>caustic [params2 = 0.9; params4 = 0.006]"`, repeated 4 times around the ring.
- `check_vanity.py` passes composite names without checking them: see it in the engine.

**Fit each variant on its body and head** (fast, no game window):
```bash
python3 $VSKILL/scripts/vanity_fit.py vanities/<name>/head/default/female $SCRATCH/fit.png -p $SCRATCH/stage \
    [--body male|female] [--head head/trooper] [--anim run forward --frame 6]
```
This renders front, left side, back and top views (body grey, head blue, vanity orange) and prints
the placed bounds and how high the vanity sits above its tag. It infers the tag from package.cfg,
and the body and head from the folder. Look for clipping into the head or body, floating, and
which way it faces. Then **fix the variant cfgs with `mdltrans`/`mdlscale`/`mdlroll`**: other heads
differ a lot in shape (`head/trooper` and `head/giraffe` are larger and their tops sit elsewhere).
Mesh coordinates move along the tag's axes, so read them from `player_tags.py`. Check animated
poses too (`--anim`, for example `jump`, `run forward`, `crouch`, `power slide`).

## 6. Verify
1. `python3 $VSKILL/scripts/check_vanity.py <name> -p $SCRATCH/stage` checks the package.cfg entry
   (declared zone, tag on male and female) and every folder the engine resolves for its style
   and cond, and runs the mapmodel `check_cfg.py` on each cfg (textures, mesh names, anim bindings).
   Fix until it reports 0 problems. `--all` audits the whole pack: shipped vanities already lack
   some head variants (pumpkin, jauwn), so report rather than fix those unless asked.
2. **See it in the engine**, through the game's own player preview (the vanity menu's renderer):
   ```bash
   python3 $VSKILL/scripts/vanity_shots.py $SCRATCH/shots -p $SCRATCH/stage \
       "<name>" "<name>:body=female,yaw=90" "head/trooper+<name>:yaw=200" \
       "<name>:aim=full" "<name>:gif,dur=2000,frames=20,up=2"
   ```
   Each argument is one shot: the vanities to wear, joined with `+` (`head/default` is added if no
   head is given), then options: `body=`, `yaw=` (0 faces the camera, 90 shows the player's right
   side, 180 the back), `pitch=`, `aim=<zone|full>` (default the item's zone), `dist=`, `up=` (aim
   above the tag), `anim=`, `at=`, `priv=`, `team=` (0 neutral as in free-for-all, 1 alpha, 2 omega),
   `gif` with `dur=`/`frames=`, and `label=`. View every image. This catches textures, masks, glow,
   tints and real lighting, which the fit can't. Shoot an item tinted by the team slot with `team=0`,
   `1` and `2`. The preview's light is flat, and bloom in game makes glow brighter than it shows.
   A GIF (`gif,dur=...`) shows a composite skin moving. Fewer than 20 frames can miss it.
3. **Set the menu thumbnail** (the mkvanity preview offset and orient, section 1):
   ```bash
   python3 $VSKILL/scripts/vanity_thumbs.py $SCRATCH/thumbs -p $SCRATCH/stage \
       <name> "<name>:0 0 0:0 -30 0:p-30" "<name>:0 0 0:0 30 0:p30" crown cat_ears
   ```
   Each tile is drawn as the vanity menu draws it: a bare ref uses its package.cfg values, and
   `ref:X Y Z:YAW PITCH ROLL[:label]` tries others. It writes `<label>.png` for each and `grid.png`
   with them all, captioned. Compare with shipped items of the zone, put the
   best in the mkvanity line, and view the image again.
4. **LODs.** Previews, both `vanity_shots.py` and the menus, never switch LOD (`MDL_NOLOD` in
   `rendermodel()`), so a LOD only shows in a match. Check the LOD cfgs, which `check_vanity.py` doesn't
   read, with the mapmodel `check_cfg.py <path to the lod1 folder> --data data` each, and look at them
   by passing the folder itself to `vanity_thumbs.py`: `"vanities/<name>/head/default/male/lod1"`.

## 7. Animating or fixing an existing vanity
- Find every folder first: `check_vanity.py <ref>`. A cfg change applies to one head or body only.
  A mesh change applies to every variant that loads it.
- Refit with `vanity_fit.py` on each variant. Change only that variant's `mdltrans`/`mdlscale`/
  rotation, and keep `proj/` in step.
- To animate, rebuild the mesh with a rig (import the existing geometry by converting it, as the
  mapmodel skill's section 6c does for OBJs, or rebuild it), then bind with `iqmanim` in **every**
  variant cfg.

## 8. Hand-off
Report: the files added under `data/vanities/` (the submodule to commit in) and the `mkvanity` line
added to package.cfg; zone, tag, cond and style, and what they mean for players; every variant and
any per-variant offsets; texture paths; which colour slots tint it and how it looks in free-for-all
and team games; anim bindings (which player anims, frames, seconds, loop);
and size. Note any heads it deliberately doesn't support. Show the fit sheet, the in-engine shots and the menu thumbnail.
