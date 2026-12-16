# Halo (vanity example)

A glowing ring that floats above the head: gold in free-for-all games, the wearer's team colour in
team games. Built with `/vanity`, shipped in the vanities pack as `vanities/halo`.

![Free-for-all](ingame_ffa.gif) ![Team alpha](ingame_team.gif)

![FFA, alpha, omega, giraffe head](colours.png) ![Fit sheet](fit.png)

- **Team colour, gold without a team.** The skin is a pale gold (`diff.png`), multiplied by the
  team's colour: `mdlmaterial 3` picks the team slot, and the mask's alpha is opaque everywhere, so
  the whole ring takes it. In free-for-all the team is neutral, whose colour is mid grey (0x808080),
  so the ring stays gold. Alpha's blue and omega's red turn it blue and red.
- **Glow.** The mask's green channel is full, and `mdlglow 280 360 0.5` pulses the glow over 2 s.
  Its blue channel (envmap) is 0 and there is no `iqmenvmap`: an envmap mixes the sky's grey into
  the colour before the glow, which washes the gold out.
- Built directly in `tag_headtop`'s frame (`import_reference(..., "tag_headtop")`), so every cfg has
  `mdlscale 100` and no offsets: the ring is 3.2 units above the tag (a head's top is 1.9 to 2.4
  above it, the giraffe's horns the highest) and 0.35 forward, over the skull.
- One `bob` action (60 frames, 2 s, sine, loops), bound with `iqmanim "*"`, so it plays whatever the
  player is doing.
- package.cfg line (Crown zone; cond 7: hidden in first person, thrown off with the head; style 4:
  a folder per head, each with a `proj/` copy):
  `mkvanity  3  "halo"  "Halo"  "tag_headtop"  7  4  [0 0 -1]  [340 0 0]`

Rebuild: `blender -b --python build_halo.py -- $SCRATCH` (from a redeclipse-base clone, after
`player_tags.py --tag tag_headtop --obj $SCRATCH/male.obj --json $SCRATCH/male.json`), then
`python3 make_textures.py halo` and `iqm halo/mesh.iqm $SCRATCH/halo.iqe`.
