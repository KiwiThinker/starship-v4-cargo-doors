"""Draw the height lines on the side view from preview_bay_location.py (python3, PIL).  usage: annotate_bay_view.py raw.png out.png"""
import sys
from PIL import Image, ImageDraw, ImageFont
W, H, SCALE, ZC = 1100, 1900, 100.0, 43.4
im = Image.open(sys.argv[1]).convert("RGB"); d = ImageDraw.Draw(im)
def fnt(n):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"):
        try: return ImageFont.truetype(p, n)
        except OSError: pass
    return ImageFont.load_default()
f, fs = fnt(22), fnt(22)
y = lambda z: H / 2 - (z - ZC) / SCALE * H
rows = [(86.85, "nose tip  86.85 m", (200, 200, 200), 0), (68.35, "NOSE CONE BASE  68.35 m", (255, 90, 90), 0),
        (50.80, "PAYLOAD BAY FLOOR  50.80 m", (255, 200, 60), 0), (48.85, "tank top (fwd dome)  48.85 m", (90, 220, 120), 1),
        (0.0, "ship base  0 m", (200, 200, 200), 0)]
for z, t, c, off in rows:
    d.line([(60, y(z)), (W - 40, y(z))], fill=c, width=2)
    d.text((700, y(z) - 28 + off * 32), t, fill=c, font=f)
def brace(z0, z1, x, label, c):
    d.line([(x, y(z0)), (x, y(z1))], fill=c, width=5)
    for z in (z0, z1): d.line([(x - 10, y(z)), (x + 10, y(z))], fill=c, width=5)
    for i, l in enumerate(label.split("\n")):
        d.text((x + 16, (y(z0) + y(z1)) / 2 - 40 + i * 28), l, fill=c, font=fs)
brace(50.80, 68.35, 70, "PAYLOAD BAY\n17.55 m\n(Starlab 17.0 m)", (255, 200, 60))
brace(0.0, 48.85, 70, "PROPELLANT TANKS\n(V4 tank section,\nunchanged)", (90, 220, 120))
brace(68.35, 86.85, 70, "NOSE CONE\n18.5 m (V4)", (255, 90, 90))
d.text((60, 14), "Starship V4 Starlab carrier: 86.85 m long, 9 m dia., doors open, Starlab inside", fill=(255, 255, 255), font=fnt(19))
im.save(sys.argv[2]); print("WROTE", sys.argv[2])
