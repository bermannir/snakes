"""Name screen before the game, and Professor Dalia calling the player by that name.

    .venv/bin/python tests/player_name.py /tmp/shots
"""
import os
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pygame  # noqa: E402
import main as M  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp"
pygame.init()
screen = pygame.display.set_mode((M.WIDTH, M.HEIGHT))
g = M.Game(screen)
K = pygame


def step(n=1):
    for _ in range(n):
        g.update(1 / 60)
        g.draw()


def key(k):
    g.handle_key(k)
    step()


# 1. the game opens on the name screen, and Enter does nothing until a name is typed
assert g.state == "name", g.state
step(3)
pygame.image.save(screen, f"{OUT}/name_empty.png")
key(K.K_RETURN)
assert g.state == "name", "empty name must not start the game"
g.handle_text("   ")
key(K.K_RETURN)
assert g.state == "name", "spaces only must not start the game"

# 2. typing (Hebrew), backspace, length limit, control characters ignored
g.handle_text("נוי")
g.handle_text("X")
key(K.K_BACKSPACE)
g.handle_text("\x08\t")
assert g.player_name == "נוי", repr(g.player_name)
step(3)
pygame.image.save(screen, f"{OUT}/name_typed.png")
long = M.Game.__new__(M.Game)
long.state, long.player_name, long.audio, long.menu_open, long.confirm_quit = "name", "", M.Audio(enabled=False), False, False
long.handle_text("A" * 40)
assert len(long.player_name) == M.NAME_MAX

# 3. Enter -> title screen; story mode -> Dalia greets the player by name
key(K.K_RETURN)
assert g.state == "title" and g.player_name == "נוי"
g.title_choice = 0
key(K.K_RETURN)
assert g.story and g.dialog, "story prologue should start"
first = g.dialog[0]
print("Dalia:", first[1])
assert first[0] == "mentor" and ("שלום נוי!" in first[1] or "Hello נוי!" in first[1]), first
assert all("{name}" not in t for _, t in g.dialog), "placeholder left in dialogue"
g.handle_key(K.K_RETURN)
step()
pygame.image.save(screen, f"{OUT}/name_dalia.png")
while g.dialog:
    if g.dialog[0][0] == "you":
        step()
        pygame.image.save(screen, f"{OUT}/name_you_speaks.png")
    g.handle_key(K.K_RETURN); g.handle_key(K.K_RETURN); step()

# 4. every story line with {name} gets the name; without a name it reads cleanly
lines = [t for ch in M.STORY for part in ch.values() if isinstance(part, list)
         for item in part for t in ([item[1]] if isinstance(item, tuple) else
                                    [item["line"][1]] if item.get("line") else [])]
named = [t for t in lines if "{name}" in t]
assert len(named) >= 8, len(named)
for t in named:
    assert "נוי" in g.personal(t) and "{" not in g.personal(t)
nameless = M.Game.__new__(M.Game)
nameless.player_name = ""
for t in named:
    out = nameless.personal(t)
    assert "{" not in out and "  " not in out and not out.startswith((",", " ")), out

# 5. replaying after R keeps the name (no second prompt)
g.state = "dead"
key(K.K_r)
assert g.state == "title" and g.player_name == "נוי", (g.state, g.player_name)
print(f"OK: name screen works, Dalia uses the name in {len(named)} lines")
