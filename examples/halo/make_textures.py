# mask.png: R spec, G glow (full), B 0 (an envmap would grey the glow), A 255 = the whole ring takes
# mdlmaterial's first slot (3, the team colour). The skin itself is the animated caustic composite.
import sys
from PIL import Image
Image.new("RGBA", (16, 16), (90, 255, 0, 255)).save(sys.argv[1] + "/mask.png")
