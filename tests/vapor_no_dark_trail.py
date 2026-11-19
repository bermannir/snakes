"""Regression test: light vapours (coffee steam, car exhaust dust, plane contrail, clouds, glows) had a black
trail/rim around them.

Light-coloured vapour drawn over a background can only make pixels lighter, so any pixel that gets DARKER
is the black fringe. Checked on a plain surface and on a macOS-like surface that carries an alpha channel.

    .venv/bin/python tests/vapor_no_dark_trail.py /tmp/shots
"""
import os
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pygame  # noqa: E402
import main as M  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp"
pygame.init()
pygame.display.set_mode((M.WIDTH, M.HEIGHT))
BG = {"sky": (80, 130, 200), "road": (58, 56, 58), "table": (150, 104, 66)}


def canvases(color):
    yield "plain", pygame.Surface((300, 200), 0, 32)
    yield "mac-alpha", pygame.Surface((300, 200), 0, 32, (0xFF0000, 0xFF00, 0xFF, 0xFF000000))


def darker_pixels(draw, bg):
    worst = []
    for kind, s in canvases(bg):
        s.fill((*bg, 255))
        draw(s)
        n = 0
        for y in range(s.get_height()):
            for x in range(s.get_width()):
                c = s.get_at((x, y))
                if c.r < bg[0] - 2 or c.g < bg[1] - 2 or c.b < bg[2] - 2:
                    n += 1
        if n:
            worst.append(f"{kind}: {n} darkened pixels")
            pygame.image.save(s, f"{OUT}/vapor_fail_{kind}.png")
    return worst


def steam(s):        # coffee mug steam (house_props)
    for j in range(8):
        rise = j / 8
        q = M.V(150, 150) + M.V(M.math.sin(j * 1.3) * 3, -8 - rise * 26)
        M.gfx.filled_circle(s, int(q.x), int(q.y), 2 + int(rise * 3), (255, 255, 255, int(70 * (1 - rise))))


def dust(s):         # dust/exhaust behind the car (draw_side_car)
    for i in range(16):
        age = i / 16
        M.aa_circle(s, (214, 182, 132, int(110 * (1 - age))), M.V(220 - age * 160, 120 - age * 30), 6 + age * 26)


def contrail(s):     # plane contrail (draw_flight)
    for j in range(26):
        q = M.V(280 - j * 7, 100 + j * 0.25)
        M.gfx.filled_circle(s, int(q.x), int(q.y), 2 + j // 6, (255, 255, 255, max(0, 150 - j * 6)))


cases = [
    ("coffee steam", steam, BG["table"]),
    ("car exhaust dust", dust, BG["road"]),
    ("plane contrail", contrail, BG["sky"]),
    ("cloud puff (soft_blob)", lambda s: [M.blit_center(s, M.soft_blob(w, h, a, (255, 255, 255)), (150, 100))
                                          for w, h, a in ((150, 50, 235), (190, 54, 160), (120, 14, 90))], BG["sky"]),
    ("glow (radial_gradient)", lambda s: M.blit_center(s, M.radial_gradient(90, (255, 240, 200), 150, 0),
                                                       (150, 100)), BG["sky"]),
]
failures = []
for name, draw, bg in cases:
    bad = darker_pixels(draw, bg)
    print(f"{name:24s} {'OK' if not bad else 'DARK TRAIL - ' + '; '.join(bad)}")
    if bad:
        failures.append(name)

if failures:
    print("FAIL:", ", ".join(failures))
    sys.exit(1)
print("OK: no black trail around steam, exhaust, contrail or clouds")
