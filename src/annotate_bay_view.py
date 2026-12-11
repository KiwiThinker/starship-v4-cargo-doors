"""Draw the height lines on the side views from preview_bay_location.py (python3, PIL).
usage: annotate_bay_view.py raw.png out.png starlab|satdeploy   (same W/H/SCALE/ZC as preview_bay_location.py)"""
import sys
from PIL import Image, ImageDraw, ImageFont
W, H, SCALE, ZC = 1100, 1900, 92.0, 39.5
MODE = sys.argv[3] if len(sys.argv) > 3 else "starlab"
im = Image.open(sys.argv[1]).convert("RGB"); d = ImageDraw.Draw(im)
def fnt(n):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"):
        try: return ImageFont.truetype(p, n)
        except OSError: pass
    return ImageFont.load_default()
f = fnt(21)
y = lambda z: H / 2 - (z - ZC) / SCALE * H
GREY, RED, GOLD, GREEN, CYAN = (200, 200, 200), (255, 90, 90), (255, 200, 60), (90, 220, 120), (90, 200, 255)
if MODE == "starlab":
    TIP, DOOR_TOP, NOSE, FLOOR, TANK = 77.20, 66.70, 58.70, 49.00, 48.85
    title = "Starlab carrier: 77.2 m (V4 70 m + 7.2 m payload section), doors open, Starlab inside"
    bay = "PAYLOAD BAY\n49.0-66.75 m\n17.75 m\n(Starlab 17.0 m)"
else:
    TIP, DOOR_TOP, NOSE, FLOOR, TANK = 70.00, 67.35, 51.50, 50.80, 48.85
    title = "SatDeploy model (template): V4 70 m, doors open, satellite inside"
    bay = "PAYLOAD BAY\n50.8-67.4 m\n16.6 m"
rows = [(TIP, f"nose tip  {TIP:.2f} m", GREY, 0), (DOOR_TOP, f"door top  {DOOR_TOP:.2f} m", CYAN, 0),
        (NOSE, f"NOSE CONE BASE  {NOSE:.2f} m", RED, 0 if MODE == "starlab" else -1),
        (FLOOR, f"PAYLOAD BAY FLOOR  {FLOOR:.2f} m", GOLD, -1 if MODE == "starlab" else 1),
        (TANK, f"tank top (fwd dome)  {TANK:.2f} m", GREEN, 1), (0.0, "ship base  0 m", GREY, 0)]
for z, t, c, off in rows:
    d.line([(60, y(z)), (W - 40, y(z))], fill=c, width=2)
    d.text((690, y(z) - 26 + off * 28 + (8 if off < 0 else 0)), t, fill=c, font=f)
def brace(z0, z1, x, label, c):
    d.line([(x, y(z0)), (x, y(z1))], fill=c, width=5)
    for z in (z0, z1): d.line([(x - 10, y(z)), (x + 10, y(z))], fill=c, width=5)
    lines = label.split("\n")
    for i, l in enumerate(lines):
        d.text((x + 16, (y(z0) + y(z1)) / 2 - 14 * len(lines) + i * 27), l, fill=c, font=f)
brace(FLOOR, DOOR_TOP + (0.05 if MODE == "starlab" else 0.05), 70, bay, GOLD)
brace(0.0, TANK, 70, "PROPELLANT TANKS\n(V4 tank section,\nunchanged)", GREEN)
brace(NOSE, TIP, 330, "NOSE CONE\n18.5 m (V4 ogive)", RED)
d.text((40, 14), title, fill=(255, 255, 255), font=fnt(18))
im.save(sys.argv[2]); print("WROTE", sys.argv[2])
