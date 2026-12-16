# Animating or converting a model that already ships

For requests like "add a breathing animation to misc/alien_egg". See `examples/alien_egg` in
redeclipse-agents for a worked case.

- **It may already be in maps.** Run `grep -l '<pack>/<name>' data/maps/*.cfg`. Binding to
  `mapmodel` changes every placed copy. Ask whether to do that, to bind the anim to `walk forward`
  (opt-in through the entity's `anim` attribute), or to make a new model. Put the answer in the plan.
- **Format order:** the engine tries `md2`, `md3`, `md5`, `obj`, `smd`, then `iqm` configs, and the
  first that loads wins. Converting an OBJ means removing its `obj.cfg`, and the one in every LOD
  folder. Leave the `.obj` files as source.
- **Keep it exactly in place.** The OBJ loader shows a vertex `(x,y,z)` at `(z,-x,y)`. After
  Blender's OBJ import, rotate the meshes 90° about Z, then check that the converted vertices match
  the originals. Keep the original `mdlscale` and every other setting, so the model looks and sits
  exactly as before.
- **Carry everything over:** the LOD folders (`mdllodpixels`, each with its own cfg and the same
  rig) and collision meshes. `objtricollide collide` becomes `iqmtricollide collide`, with the mesh
  weighted fully to `Root` and a material named `collide`. Preview with `--hide collide`.
- **The IQM loader ignores bone scale**, so a swell or pulse can't scale a bone. Instead, push a few
  bones outward from the centre, and weight each vertex by its direction from the centre. Keep the
  underside on `Root`, so the base doesn't lift off the floor.
