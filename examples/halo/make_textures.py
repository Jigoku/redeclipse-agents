# diff.png: pale gold, brightest along the outer and top of the tube (V runs around the tube).
# The team slot multiplies it: neutral grey (FFA) leaves it gold, a team colour turns it that colour.
# mask.png: R spec, G glow (full), B 0 (an envmap would grey the glow), A 255 = the whole ring takes mdlmaterial's first slot.
import sys, math
from PIL import Image
out = sys.argv[1]; N = 64
d = Image.new("RGB", (N, N)); m = Image.new("RGBA", (N, N))
for y in range(N):
    k = 0.8 + 0.2 * math.cos(2 * math.pi * (y + 0.5) / N)
    c = tuple(int(255 * min(1, v * k)) for v in (1.0, 0.8, 0.42))
    for x in range(N):
        d.putpixel((x, y), c); m.putpixel((x, y), (90, 255, 0, 255))
d.save(out + "/diff.png"); m.save(out + "/mask.png")
