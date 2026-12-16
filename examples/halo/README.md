# Halo (vanity example)

A spinning halo worn in the Crown zone at `tag_headtop`, built with `/vanity`.

![In game](ingame_spin.gif) ![Fit sheet](fit.png)

- Built directly in the tag's frame (`import_reference(..., "tag_headtop")`), so `iqm.cfg` needs
  `mdlscale 100` and no offsets. It floats 3.2 units above the tag.
- One `spin` action (60 frames, 2 s, linear loop) on a bone along the tag's Z axis, bound with
  `iqmanim "*"`, so it turns whatever the player is doing.
- Textures are the shipped crown's, through `/vanities/crown/...`.
- package.cfg line (style 0: one model for every head and body; cond 1: hidden in first person):
  `mkvanity  3  "halo"  "Halo"  "tag_headtop"  1  0  [0 0 0]  [0 0 0]`

To try it, copy `mesh.iqm` and `iqm.cfg` to `data/vanities/halo/` and add the line above.
