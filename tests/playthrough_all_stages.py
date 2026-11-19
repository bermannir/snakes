import os, sys, time, random
os.environ["SDL_VIDEODRIVER"] = "dummy"
sys.path.insert(0, "/Users/ASUS/PycharmProjects/snakes_game")
import pygame
import main as M
OUT = sys.argv[1]
pygame.init(); screen = pygame.display.set_mode((M.WIDTH, M.HEIGHT))
t0 = time.time(); g = M.Game(screen); g.start_house(); print("init %.2fs" % (time.time() - t0))
K = pygame; p = g.player
times = []
def step(n=1):
    for _ in range(n):
        a = time.perf_counter(); g.update(1/60); g.draw(); times.append(time.perf_counter() - a)
def shot(name, n=1):
    step(n); pygame.image.save(screen, f"{OUT}/{name}.png")
def key(k): g.handle_key(k); step(1)
def put_near(obj, off=(20, 0)):
    obj.pos = p.pos + M.V(off)
    if hasattr(obj, "trail"): obj.trail.reset(obj.pos, 0)
def catch_ground_snakes(target):
    """bag snakes until the stage goal is reached"""
    guard = 0
    while g.stage_earned < target and g.state == "field" and guard < 200:
        guard += 1
        sp = random.choice([s for s in g.stage["species"] if not s["arboreal"]])
        sn = M.Snake(sp, p.pos + (20, 0), bonus_ok=False); g.snakes.append(sn)
        key(K.K_RETURN)
        if p.held and p.held.state == "striking": key(K.K_SPACE)
        key(K.K_e)
    print("  stage earned", g.stage_earned, "state", g.state)

# ---------- stage 1: house -> desert
for k, v in M.HOUSE_ITEMS.items():
    p.pos = M.V(v["pos"]); step(); key(K.K_RETURN)
p.pos = M.V(M.HOUSE_DOOR); t = time.time(); key(K.K_RETURN); print("world build+drive start %.2fs" % (time.time() - t))
[key(K.K_RETURN) for _ in range(3)]; step(2); assert g.state == "field", g.state
key(K.K_n); step(5)
p.hp = 400
# critters + bonus snakes for screenshots
for i, kind in enumerate(["gerbil", "jerboa"]):
    c = M.Critter(kind, p.pos + (60 + i * 40, 60)); c.pause = True; g.critters.append(c)
for i, b in enumerate(["eggs", "mating", "eating"]):
    sn = M.Snake(M.SPECIES_ASIA[2], p.pos + M.V(-120 + i * 110, -110)); sn.bonus = b; g.snakes.append(sn)
g.night = False; g.day_left = M.NIGHT_WAIT_SECONDS; shot("01_asia_bonus_critters_day")
g.night = True
# catch a jerboa
c = g.critters[-1]; put_near(c); key(K.K_RETURN); assert p.held is c; key(K.K_e); print("  food", p.food)
catch_ground_snakes(100)
assert g.cave
p.pos = M.V(g.cave); step(); key(K.K_RETURN); assert g.state == "boss"
g.boss.hp = 10; p.facing = (g.boss.pos - p.pos).normalize(); p.pos = g.boss.pos + M.V(0, 60); p.facing = M.V(0, -1)
key(K.K_SPACE); step(3); assert g.state == "clear", g.state
shot("02_clear_stage1")
key(K.K_RETURN); [key(K.K_RETURN) for _ in range(1)]; step(2); assert g.state == "house" and g.stage_i == 1, g.state
# pet: put in aquarium and feed
p.pos = M.V(770, 200); key(K.K_RETURN); print("  pet:", g.pet["name"], "| msg:", g.msg)
key(K.K_RETURN); print("  feed msg:", g.msg, "fed", g.pet_fed)
shot("03_house_pet", 10)

# ---------- stage 2: Africa forest, tree ambush
p.pos = M.V(M.HOUSE_DOOR); key(K.K_RETURN); [key(K.K_RETURN) for _ in range(3)]; step(2); assert g.state == "field", g.state
shot("04_africa_day", 3)
key(K.K_n); step(3)
tree = min(g.trees, key=lambda t: t["pos"].distance_to(p.pos))
tree["hidden"] = M.SPECIES_AFRICA[3]
p.pos = tree["pos"] + M.V(tree["canopy"] * 0.9, 0); step(); shot("05_africa_tail_hint")
p.pos = tree["pos"] + M.V(tree["canopy"] * 0.4, 20); step(2)
print("  ambush held:", p.held and p.held.sp["name"], p.held and p.held.state)
shot("06_africa_ambush")
key(K.K_SPACE); key(K.K_e)
catch_ground_snakes(100); assert g.state == "clear"; key(K.K_RETURN); key(K.K_RETURN)
key(K.K_RETURN)

# ---------- stage 3: Europe forest, friend, traps, hunters
p.pos = M.V(M.HOUSE_DOOR); key(K.K_RETURN); [key(K.K_RETURN) for _ in range(3)]; step(2); assert g.state == "field", g.state
key(K.K_n); step(3)
p.pos = g.friend.pos + (40, 0); step(); key(K.K_RETURN); print("  friend joined:", g.friend.joined)
sn = M.Snake(M.SPECIES_EUROPE[0], p.pos + (200, -60)); g.snakes.append(sn)
shot("07_europe_friend_campfire", 30)
# step on an empty trap
tr = next(t for t in g.traps if not t.animal); p.pos = M.V(tr.pos); hp0 = p.hp; step(2)
print("  trap: hp", hp0, "->", p.hp, "stuck", round(p.stuck, 2))
step(80)
# trapped animal: let hunters catch us once
tr = next(t for t in g.traps if t.animal); p.pos = tr.pos + (100, 0); step(2)
print("  alert:", bool(g.alert)); step(60 * 6); shot("08_europe_hunters")
pts = p.points; step(60 * 5); print("  state after timeout:", g.state, "points", pts, "->", p.points)
shot("09_cage"); step(60 * 5); print("  back to:", g.state)
# trapped animal: free it in time
p.pos = tr.pos + (30, 0); step(2); shot("10_europe_trap_animal"); key(K.K_t); print("  freed:", g.msg)
catch_ground_snakes(100); assert g.state == "clear"; key(K.K_RETURN); key(K.K_RETURN)

# ---------- stage 4: America desert, rarest snake, bull
p.pos = M.V(M.HOUSE_DOOR); key(K.K_RETURN); [key(K.K_RETURN) for _ in range(3)]; step(2); assert g.state == "field", g.state
print("  friend in stage 4:", g.friend and g.friend.joined)
key(K.K_n); step(3)
for i, sp in enumerate(M.SPECIES_AMERICA):
    sn = M.Snake(sp, p.pos + M.V(-200 + i * 80, 120 if i % 2 else -120), bonus_ok=False); g.snakes.append(sn)
g.critters.append(M.Critter("kangaroo_rat", p.pos + (60, 40)))
g.night = False; g.day_left = M.NIGHT_WAIT_SECONDS; shot("11_america_species_day", 2); g.night = True
cat = M.Snake(M.SPECIES_AMERICA[-1], p.pos + (20, 0), bonus_ok=False); g.snakes.append(cat)
key(K.K_RETURN); key(K.K_SPACE); key(K.K_e); print("  rarest bagged, stage earned", g.stage_earned, "cave", g.cave is not None)
p.pos = M.V(g.cave); step(); key(K.K_RETURN); assert g.state == "boss"
shot("12_bull", 70)
for _ in range(200):
    if g.state != "boss": break
    p.facing = (g.boss.pos - p.pos).normalize() if g.boss.pos != p.pos else p.facing
    p.hp = 500; key(K.K_SPACE); step(20)
print("  after bull fight:", g.state, "bull hp", g.boss.hp)
shot("13_won", 30)
print("frame avg %.1fms max %.1fms" % (1000 * sum(times) / len(times), 1000 * max(times)))
