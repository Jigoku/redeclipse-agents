# Halo (vanity example)

A ring of glowing plasma that floats above the head: gold in free-for-all games, the wearer's team
colour in team games. Built with `/vanity`, shipped in the vanities pack as `vanities/halo`.

![Plasma, close up](ingame_plasma.gif) ![Team alpha](ingame_team.gif)

![FFA, alpha, omega, close up](colours.png)

![Menu thumbnails: the halo as configured, the first try edge-on, the crown and cat ears, and the halo's lod1](menu.png)

![Fit sheet](fit.png)

- **Plasma skin.** The skin is the engine's animated `caustic` composite,
  `"<comp:1,-256,2>caustic [params2 = 0.9; params4 = 0.006]"`: flowing energy lines over a base
  glow, redrawn every frame. It draws luminance and alpha only, so it needs BPP 2 (at the default
  RGBA it comes out red and green). The mesh's UVs repeat it 4 times around the ring
  (`UVREPEAT` in `build_halo.py`) so it isn't stretched along it.
- **Team colour, gold without a team.** The grey plasma is multiplied by `mdlcolor 1 0.8 0.42` (gold)
  and by the team colour: `mdlmaterial 3` picks the team slot, and the mask's alpha is opaque
  everywhere, so the whole ring takes it. In free-for-all the team is neutral, whose colour is mid
  grey (0x808080), so the ring stays gold. Alpha's blue and omega's red turn it blue and red, a
  little warmed by the gold, which is why the gold is pale.
- **Glow.** The mask's green channel is full, and `mdlglow 280 360 0.5` pulses the glow over 2 s.
  Its blue channel (envmap) is 0 and there is no `iqmenvmap`: an envmap mixes the sky's grey into
  the colour before the glow, which washes it out.
- Built directly in `tag_headtop`'s frame (`import_reference(..., "tag_headtop")`), so every cfg has
  `mdlscale 100` and no offsets: the ring is 3.2 units above the tag (a head's top is 1.9 to 2.4
  above it, the giraffe's horns the highest) and 0.35 forward, over the skull.
- **768 triangles** (a 48 x 8 segment torus), and a **LOD** of 288 (24 x 6), `lod1.iqm`, drawn once
  the halo is under 128 pixels wide: `mdllodpixels lod1 128` in every variant cfg, and a `lod1/`
  folder under every variant and every `proj/`. Both meshes come from `build_halo.py` (`MESHES`),
  with the same rig, anim and UVs. Previews never switch LOD, so the lod1 tile above names its folder.
- One `bob` action (60 frames, 2 s, sine, loops), bound with `iqmanim "*"`, so it plays whatever the
  player is doing.
- **Menu thumbnail.** The first try, `[0 0 -1] [340 0 0]`, showed the ring edge-on as a bar. On a model
  built in the tag's frame pitch tips it towards the camera, so `[0 0 0] [0 -30 0]`. The thumbnail
  frames the model on its own bounds, so it needs no offset. Found with `vanity_thumbs.py`, which renders through the `/preview` skill.
- package.cfg line (Crown zone; cond 7: hidden in first person, thrown off with the head; style 4:
  a folder per head, each with a `proj/` copy):
  `mkvanity  3  "halo"  "Halo"  "tag_headtop"  7  4  [0 0 0]  [0 -30 0]`

Rebuild: `blender -b --python build_halo.py -- $SCRATCH` (from a redeclipse-base clone, after
`player_tags.py --tag tag_headtop --obj $SCRATCH/male.obj --json $SCRATCH/male.json`), then
`python3 make_textures.py halo`, `iqm halo/mesh.iqm $SCRATCH/halo.iqe` and
`iqm halo/lod1.iqm $SCRATCH/halo_lod1.iqe`.
