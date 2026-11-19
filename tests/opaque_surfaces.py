"""Regression test: rocks/bushes beside the road punched see-through rectangles into the scenery.

On macOS the display surface has an alpha channel, so a plain pygame.Surface(size) inherits it. Blitting a
soft shadow / anti-aliased pebble onto such a surface overwrote its alpha with 0 around every rock and bush,
which showed up as boxes on screen. The headless dummy driver has no alpha, so this test emulates the macOS
format: any Surface created without SRCALPHA and without an explicit depth gets an alpha channel.

    .venv/bin/python tests/opaque_surfaces.py /tmp/shots
"""
import os
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pygame  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp"
MAC_MASKS = (0xFF0000, 0xFF00, 0xFF, 0xFF000000)
_Surface = pygame.Surface


class MacLikeSurface(_Surface):
    """pygame.Surface as it behaves under a macOS display: implicit format includes an alpha channel."""

    def __init__(self, size, flags=0, depth=0, masks=None):
        if not flags & pygame.SRCALPHA and depth == 0 and masks is None:
            super().__init__(size, flags, 32, MAC_MASKS)
        elif masks is not None:
            super().__init__(size, flags, depth, masks)
        elif depth:
            super().__init__(size, flags, depth)
        else:
            super().__init__(size, flags)


pygame.Surface = MacLikeSurface
import main as M  # noqa: E402

pygame.init()
pygame.display.set_mode((M.WIDTH, M.HEIGHT))
g = M.Game(pygame.display.get_surface())
g.screen = pygame.Surface((M.WIDTH, M.HEIGHT))          # alpha-carrying "display", like on a Mac
g.screen.fill((255, 255, 255, 255))


def holes(surf, rect=None):
    rect = pygame.Rect(rect or surf.get_rect())
    return sum(1 for y in range(rect.top, rect.bottom, 2) for x in range(rect.left, rect.right, 2)
               if surf.get_at((x, y)).a < 255)


failures = []
for name, surf in (("road", g.road), ("ground", g.ground), ("sky", g.sky)):
    n = holes(surf)
    print(f"{name:8s} transparent pixels (sampled): {n}")
    if n:
        failures.append(name)

# every solid background/texture the game keeps must be built without an alpha channel
for name, surf in vars(g).items():
    if isinstance(surf, _Surface) and not surf.get_flags() & pygame.SRCALPHA and surf is not g.screen \
            and surf.get_masks()[3]:
        failures.append(f"self.{name} has an alpha channel")

# The frame on a Mac-like (alpha) display must look exactly like the same frame on a plain display.
mac_screen, ref_screen = g.screen, _Surface((M.WIDTH, M.HEIGHT))
for tint in (None, (118, 196, 112), (255, 188, 160)):
    for elapsed in (0.3, 0.47, 1.9):
        frames = []
        for g.screen in (mac_screen, ref_screen):
            g.time = 0
            g.draw_drive("", elapsed, tint)
            frames.append(g.screen)
        bad = sum(1 for y in range(428, M.HEIGHT, 2) for x in range(0, M.WIDTH, 2)
                  if max(abs(a - b) for a, b in zip(frames[0].get_at((x, y))[:3], frames[1].get_at((x, y))[:3])) > 3)
        if bad:
            failures.append(f"drive tint={tint} t={elapsed}: {bad} wrong pixels by the road")
g.screen = mac_screen
pygame.image.save(g.screen, f"{OUT}/opaque_drive.png")

if failures:
    print("FAIL:", *failures, sep="\n  ")
    sys.exit(1)
print("OK: roadside rocks and bushes leave no see-through rectangles")
