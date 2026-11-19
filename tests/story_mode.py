"""Headless story-mode playthrough: all 4 chapters, every mission, dialogue, ranks and the certificate.

    .venv/bin/python tests/story_mode.py /tmp/shots
"""
import os
import random
import sys
import time

os.environ["SDL_VIDEODRIVER"] = "dummy"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pygame  # noqa: E402
import main as M  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp"
random.seed(2026)        # snakes' bite attempts / tree drops are random: fix them so the run is repeatable
pygame.init()
screen = pygame.display.set_mode((M.WIDTH, M.HEIGHT))
g = M.Game(screen)
K = pygame
p = g.player
times = []


def step(n=1):
    for _ in range(n):
        a = time.perf_counter()
        g.update(1 / 60)
        g.draw()
        times.append(time.perf_counter() - a)


def key(k):
    g.handle_key(k)
    step()


def shot(name):
    step()
    pygame.image.save(screen, f"{OUT}/story_{name}.png")


def finish_dialog(name=None):
    n = 0
    while g.dialog:
        if name and n == 0:
            key(K.K_RETURN)          # first press only completes the typewriter
            shot(name)
        key(K.K_RETURN)
        key(K.K_RETURN)
        n += 1
    return n


def missions():
    return {q["id"]: q["id"] in g.story.done for q in g.story_quests()}


def bag_snake(sp, pin=True, **attrs):
    sn = M.Snake(sp, p.pos + (20, 0), bonus_ok=False)
    for k_, v_ in attrs.items():
        setattr(sn, k_, v_)
    g.snakes.append(sn)
    key(K.K_RETURN)
    if p.held and p.held.state == "striking":
        if pin:
            key(K.K_SPACE)
        else:
            p.held.strike_timer = 0.01
            step(2)
    finish_dialog()
    for _ in range(M.CONSTRICT_TAPS):
        if p.constrict > 0:
            key(K.K_SPACE)
    finish_dialog()
    key(K.K_e)
    finish_dialog()


def bag_critter(kind):
    c = M.Critter(kind, p.pos + (16, 0))
    g.critters.append(c)
    key(K.K_RETURN)
    key(K.K_e)
    finish_dialog()


def go_field():
    p.pos = M.V(M.HOUSE_DOOR)
    key(K.K_RETURN)
    assert g.state == "travel", g.state
    while g.state == "travel":
        key(K.K_RETURN)
    print("   arrive dialogue lines:", finish_dialog("arrive%d" % g.stage_i))
    g.day_left = 0.01
    step(2)
    print("   night dialogue lines:", finish_dialog())


def reach_points():
    sp = next(s for s in g.stage["species"] if s["bite"] == "harmless" and not s["arboreal"]) \
        if any(s["bite"] == "harmless" and not s["arboreal"] for s in g.stage["species"]) else g.stage["species"][0]
    while g.stage_earned < M.TARGET_POINTS:
        bag_snake(sp)


# ---------- name screen, then title: choose story mode
assert g.state == "name", g.state
g.handle_text("Nir")
key(K.K_RETURN)
assert g.state == "title" and g.player_name == "Nir", (g.state, g.player_name)
key(K.K_DOWN)
key(K.K_UP)
assert g.title_choice == 0
shot("title")
key(K.K_RETURN)
print("mode:", "story" if g.story else "free", "| state", g.state)

# ---------- chapter 1, home
assert "Nir" in g.dialog[0][1], g.dialog[0]
print("prologue lines:", finish_dialog("prologue"))
p.pos = M.V(M.HOUSE_DOOR)
key(K.K_RETURN)
print("door before gear ->", g.state, "|", g.msg)
for item in ("boots", "bag", "hook", "book", "medkit", "antivenom"):
    p.pos = M.V(M.HOUSE_ITEMS[item]["pos"])
    step()
    key(K.K_RETURN)
    finish_dialog()
shot("house_missions")
print("home missions:", missions())

# ---------- chapter 1, field
go_field()
bag_snake(M.SPECIES_ASIA[0])                              # harmless black whip snake
bag_snake(M.SPECIES_ASIA[5])                              # pin a Palestine viper
p.inventory.add("book")
key(K.K_b)
finish_dialog()
key(K.K_b)
bag_critter("gerbil")
bag_snake(M.SPECIES_ASIA[7], pin=False)                   # get bitten once by a cobra relative -> tip
p.poison = 0
shot("field_missions")
print("field missions before points:", missions())
reach_points()
finish_dialog()
print("chapter 1 ready:", g.story_ready(), "| cave:", g.cave is not None)
p.pos = M.V(g.cave)
key(K.K_RETURN)
assert g.state == "boss"
g.boss.hp = 0
step(2)
print("after boss:", g.state, "| end dialogue lines:", finish_dialog("ch1_end"))
shot("clear1")

# ---------- chapters 2-4
for ch in range(1, 4):
    key(K.K_RETURN)                                       # clear screen -> flight home
    while g.state == "travel":
        key(K.K_RETURN)
    print(f"chapter {ch + 1} home intro lines:", finish_dialog())
    go_field()
    st = g.stage
    if ch == 1:
        tree_sp = next(s for s in st["species"] if s["arboreal"])
        bag_snake(tree_sp, ambushed=True)                 # survive a snake dropping from a tree + tree snake
        bag_critter("frog")
    if ch == 2:
        p.pos = g.friend.pos + (40, 0)
        step()
        key(K.K_RETURN)
        finish_dialog()
        tr = next(t for t in g.traps if t.animal)
        p.pos = tr.pos + (30, 0)
        step()
        finish_dialog()
        key(K.K_t)
        finish_dialog()
        for sp in st["species"][:3]:
            bag_snake(sp)
    if ch == 3:
        bag_snake(M.SPECIES_AMERICA[6])                   # a rattlesnake
        bag_snake(M.SPECIES_AMERICA[0], pin=False)        # kingsnake bite -> constrict -> break free
        bag_snake(M.SPECIES_AMERICA[-1])                  # the rarest snake (star mission)
    reach_points()
    finish_dialog()
    print(f"chapter {ch + 1} missions:", missions(), "| state", g.state)
    if g.stage["boss"]:
        p.pos = M.V(g.cave)
        key(K.K_RETURN)
        g.boss.hp = 0
        step(2)
    print(f"chapter {ch + 1} -> {g.state} | end dialogue lines:", finish_dialog("ch%d_end" % (ch + 1)))
    shot("clear%d" % (ch + 1))

stars = [q for c in M.STORY for q in c["home"] + c["field"] if q["optional"]]
print("final state:", g.state, "| stars:", sum(q["id"] in g.story.done for q in stars), "/", len(stars))
print("frame avg %.1fms max %.1fms" % (1000 * sum(times) / len(times), 1000 * max(times)))
