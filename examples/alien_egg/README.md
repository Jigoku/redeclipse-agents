# Alien egg: breathing animation added to an existing model

Made with `/redeclipse-mapmodel add a breathing animation to misc/alien_egg`.

![breathing in-game](ingame_breathe.gif)

In the engine (made with `ingame_shots.py`). The Blender preview sheet, with the bind
pose and key frames of each action:

![preview](preview.png)

This example changes a model that already ships. `misc/alien_egg` was a static OBJ (with two
detail levels and a hidden collision mesh), placed in 10 maps. The skill converted it to IQM
with a rig, so every placed egg now breathes.

- **The breath:** a 3 s loop bound to `mapmodel`. It inhales over 1.3 s, holds briefly, then
  exhales more slowly, with eased motion. At the peak the egg is about 5% wider (9.8 to 10.3
  world units) and its top rises about 0.4. The base never moves. The entity's `aspeed`
  attribute scales the speed.
- **The rig:** the engine's IQM loader ignores bone scale, so the swell comes from five bones
  pushed outward from the egg's centre (±X, ±Y, up). Each vertex is weighted by its direction
  from the centre, and the underside stays on `Root` so the egg stays on the floor.
- **Nothing else changes:** every converted vertex lands exactly where the OBJ loader put the
  original, in all three detail levels. Textures, UVs, `mdlscale 600`, glow, spec and the
  triangle collision (`iqmtricollide collide`, still the resting shape) are unchanged.

## Files
- `build_alien_egg.py`: converts and rigs the original `mesh.obj` files (main model and both LODs)
- `mesh.iqm`, `iqm.cfg`, `lod1/`, `lod2/`: the converted model and its detail levels
- `preview.png`: the skill's contact sheet (rest pose, then the breath's start, peak and end;
  made with `--hide collide`)

## Use it
In a `redeclipse-base` clone, copy the files over `data/misc/alien_egg/`, keeping the `lod1/`
and `lod2/` folders. Then delete the three `obj.cfg` files: the engine tries OBJ before IQM, so
they would load the old, still egg. Keep the `.obj` files as the rebuild source. The textures
are already there.

```bash
cp -r examples/alien_egg/{mesh.iqm,iqm.cfg,lod1,lod2} /path/to/redeclipse-base/data/misc/alien_egg/
rm /path/to/redeclipse-base/data/misc/alien_egg/{,lod1/,lod2/}obj.cfg
```

## Rebuild it
The script reads the original OBJ files from a `redeclipse-base` clone:
```bash
blender --background --python examples/alien_egg/build_alien_egg.py -- /path/to/redeclipse-base/data/misc/alien_egg
iqm examples/alien_egg/mesh.iqm examples/alien_egg/mesh.iqe
iqm examples/alien_egg/lod1/mesh.iqm examples/alien_egg/lod1.iqe
iqm examples/alien_egg/lod2/mesh.iqm examples/alien_egg/lod2.iqe
```

## License
The model is adapted from "Fantasy Egg" (https://skfb.ly/6zXCH) by Aki_Kato, licensed under
[Creative Commons Attribution 4.0](http://creativecommons.org/licenses/by/4.0/). It was converted
from OBJ to IQM and a breathing animation was added. This adaptation's model files, textures and
images are licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The
build script is zlib.
