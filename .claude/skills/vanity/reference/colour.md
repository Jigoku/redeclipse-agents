# Colour: player, team and weapon tints, glow, and animated skins

## Colour slots (`getplayermaterials` in `src/game/game.cpp`, the model shader in `config/glsl/model.cfg`)
Every player carries four colour slots, which its vanities share:

| slot | colour | in free-for-all | in team games |
|---|---|---|---|
| 1 | body (the player's chosen colour) | that colour | that colour |
| 2 | accent (their second colour) | that colour | that colour |
| 3 | team | neutral **mid grey, 0x808080** (`teamneutralcolour`) | alpha 0x3030F0, omega 0xF03030 |
| 4 | the weapon held (its colour, dimmed as the clip empties) | | |
| 0 | none: white, so the texture shows as it is | | |

Players can remap slots 1 to 3 with their `playertone*` settings, and prize and hacked players pulse
in place of them, so treat these as the defaults.

`mdlmaterial a b c split` picks up to three slots, and the **mask's alpha** chooses between them per
pixel (the "palette" areas). The texture is **multiplied** by the chosen colour, so paint palette
areas pale or white.
- `mdlmaterial a` or `mdlmaterial a b` (split 0): alpha 255 takes slot a and alpha 0 takes slot b,
  with a smooth blend between. With no mask, or mask alpha 255 everywhere, the whole item takes a.
- `mdlmaterial a b c 0.5` (the body-style split): alpha 255 takes a, 128 takes c and 0 takes b.
- `mdlmaterial 0` means no tint. **Leaving it out tints with slot 1**, the body colour
  (`material1(1)` in `shaderparams`, `src/engine/animmodel.h`), so a fixed-colour skin needs the 0. The menu
  thumbnail doesn't show the tint: look at it worn.
- `mdlcolor -1` takes the instance's colour (the preview tint), which is the usual setting.
  `mdlcolor r g b` multiplies the whole skin by a fixed colour in its place (the alpha, fading,
  is still the instance's). It's multiplied in, so it tints a greyscale skin and the glow too.

## Glow and envmap
- The glow (mask G) is the tinted colour times the glow scale, so a glowing palette area glows in
  that colour. `mdlglow percent max pulse` scales and pulses it (`pulse` in cycles per second, so
  0.5 is one cycle in 2 s). Where mask G is full, 100% or more is fully emissive and unlit.
- An envmap (mask B with `iqmenvmap`) mixes the sky's reflection into the colour **before** the
  glow, which greys a glowing tint out. Leave B at 0 on anything that should glow a clean colour.

## Team colour with its own look in free-for-all
There's no condition on game mode: the same cfg draws in every game. This works because neutral is
grey: paint the palette area in the free-for-all colour and use slot 3. Grey (0.5) times the
texture gives a darker copy (raise the glow or the texture's brightness to make up for it), and a
saturated team colour times a pale texture still reads as the team's colour. A strongly saturated
texture spoils the team colours (gold times blue is muddy), so keep it pale. The halo
(`examples/halo` in redeclipse-agents) is a greyscale skin times `mdlcolor 1 0.8 0.42` times
`mdlmaterial 3`: gold in free-for-all, and blue or red for the teams. Check with `team=0`, `1` and
`2` in `vanity_shots.py`.

## The wearer's pattern (mixer)
The pattern a player picks (`playermixer`, the `addmixer` list in `data/mixers/package.cfg`) is a
**mixer**: an RGBA texture in the body's UV layout whose channels choose, per pixel, the body,
accent, team and weapon colours in order (the `x` option in `config/glsl/model.cfg`: a channel at 0
takes its colour, at 1 leaves what's under it). A vanity can wear the same pattern:
- `mdlmixer 2` lets the skin take the instance's mixer even though the vanity isn't the first
  model drawn (`skin::mixertex()` and `setmixer()` in `src/engine/animmodel.h`); `mdlmixer 1` only
  lets the player's own model take it. The default heads use 2.
- `iqmmixertex * "/actors/player/mixer.png"` is the fallback when the instance has none.
- The mixer is **sampled at the vanity's own UVs**, so lay its UVs over the part of the body's
  layout the pattern should continue from. The `plates` vanity maps each plate's faces onto the
  strip of back beside it (spine at u≈0.503, v≈0.62 at the neck to 0.89 mid-back, ≈0.038 u a unit
  across), so stripes run from the back into the plates. Read the body's UVs and posed positions
  from `actors/player/male/RE_Player_male.iqm` and `player_tags.py --obj` (same vertex order).
- The diffuse shares those UVs: paint it pale, as the mixer multiplies it by the colours. Leave
  `mdlmaterial` out; the mixer's channels replace it.
- The menu thumbnail has no mixer, so it shows the bare diffuse.
- Shoot it with `vanity_shots.py ... "<name>:mixer=tiger"`. In the back region, `split` has the
  most team channel, so use it with `team=1` and `2`.

## Animated skins: composites (`UI::composite` in `src/engine/ui.cpp`)
A skin can be a texture the engine draws every frame from a UI shader. Use
`"<comp:DELAY,SIZE,BPP>NAME [ARGS]"` in `iqmskin` like any texture (the plasma rifle's screen and the
RGB keyboard vanity use them).
- NAME is a `newui NAME $SURFACE_COMPOSITE` in `config/comp/*.cfg`. Examples: `caustic` (flowing
  energy lines over a 0.5 base, tiles seamlessly), `electric` (crackling bolts from a centre,
  round, doesn't tile), `fire`, `bubble`, `noise`, `clouds`/`cloudlayer`, `plasmascr`, `rainbow`
  (recolours a texture) and `distort*` (warps one). Read the file for what it draws and its
  `localargs` defaults.
- DELAY is the ms between redraws: 1 for every frame (held to `compositemindelay`, 16 ms), or
  negative for a fixed rate. SIZE: 0 or more multiplies `compositesize`, and negative is pixels
  (`-256`). BPP: 1 R, 2 RG, 3 RGB, 4 RGBA (the default).
- **Most composites write luminance to R and alpha to G** (`fragcolor.rg = ...`: caustic, electric,
  fire, bubble). Give them **BPP 2**, which samples as grey with alpha. At the default RGBA they
  come out red and green.
- ARGS is cubescript run before it draws, to set its args, such as
  `[params2 = 0.9; params4 = 0.006]` (for `localargs params [...]`, `params1` to `params4`). Equal
  names share one texture.
- A greyscale composite gets its colour from `mdlcolor` and `mdlmaterial`, and the mask still sets
  spec, glow and the palette areas. Its UVs are the mesh's, so repeat them along long thin parts
  (scale U in Blender) so a tiling pattern isn't stretched. The halo uses
  `"<comp:1,-256,2>caustic [params2 = 0.9; params4 = 0.006]"`, repeated 4 times around the ring.
- `check_cfg.py` passes composite names without checking them, so look at the result in the engine
  with a GIF of at least 20 frames.
