import os, sys, time, random
os.environ["SDL_VIDEODRIVER"] = "dummy"
sys.path.insert(0, "/Users/ASUS/PycharmProjects/snakes_game")
import pygame
import main as M
OUT = sys.argv[1]
pygame.init(); screen = pygame.display.set_mode((M.WIDTH, M.HEIGHT))
g = M.Game(screen); g.start_house(); K = pygame; p = g.player
times = []
def step(n=1):
    for _ in range(n):
        a = time.perf_counter(); g.update(1/60); g.draw(); times.append(time.perf_counter() - a)
def shot(name, n=1): step(n); pygame.image.save(screen, f"{OUT}/{name}.png")
def key(k): g.handle_key(k); step(1)

# ---- house: all items incl. medkit + antivenom
for k, v in M.HOUSE_ITEMS.items():
    p.pos = M.V(v["pos"]); step(); key(K.K_RETURN)
print("inventory", sorted(p.inventory), "kit", p.medkit_uses, "vials", p.antivenom)
# player facing 4 directions in the house (composite)
comp = pygame.Surface((4 * 140, 140)); comp.fill((150, 110, 74))
for i, f in enumerate([M.V(0, 1), M.V(1, 0), M.V(0, -1), M.V(-1, 0)]):
    sub = pygame.Surface((140, 140)); sub.fill((176, 132, 92))
    M.draw_person(sub, (70, 112), f, walk=i * 0.8, moving=1, hook=True, light=i % 2 == 0)
    comp.blit(sub, (i * 140, 0))
pygame.image.save(pygame.transform.smoothscale(comp, (4 * 280, 280)), f"{OUT}/01_person_4dirs.png")
comp = pygame.Surface((3 * 140, 140)); comp.fill((176, 132, 92))
M.draw_person(comp, (70, 112), M.V(0.3, 1), 0.5, 1, shirt=(70, 110, 150), hat=(196, 58, 48), pack=(96, 64, 40), hook=True, cap=True)
M.draw_person(comp, (210, 112), M.V(1, 0.2), 0.5, 1, shirt=(222, 112, 32), hat=(70, 76, 44), pack=(60, 50, 40), light=True, cap=True)
M.draw_person(comp, (350, 112), M.V(0, 1), 0, 0, hook=True, poison=10)
pygame.image.save(pygame.transform.smoothscale(comp, (3 * 280, 280)), f"{OUT}/02_friend_hunter_poisoned.png")
p.pos = M.V(560, 470); shot("03_house")

# ---- travel phases
p.pos = M.V(M.HOUSE_DOOR); key(K.K_RETURN); assert g.state == "travel"
phases = []
for _ in range(60 * 10):
    if g.state != "travel": break
    name = g.phases[g.phase_i][0]
    if not phases or phases[-1] != name: phases.append(name)
    el = g.phases[g.phase_i][1] - g.timer
    if abs(el - 1.6) < 0.01: pygame.image.save(screen, f"{OUT}/04_travel_{name}.png")
    step()
print("travel phases:", phases, "->", g.state)
assert g.state == "field"

# ---- venom poisoning + healing
key(K.K_n); step(3)
viper = M.Snake(M.SPECIES_ASIA[2], p.pos + (20, 0), bonus_ok=False); g.snakes.append(viper)
key(K.K_RETURN)
if p.held.state == "striking":
    step(60)   # don't pin -> get bitten
print("after bite: hp", round(p.hp, 1), "poison", round(p.poison, 1), "dps", round(p.poison_dps, 2))
hp1 = p.hp; step(120); print("2s later hp", round(p.hp, 1), "(dropping:", p.hp < hp1, ")")
shot("05_poisoned_hud")
key(K.K_v); print("after V: poison", p.poison, "vials", p.antivenom, "|", g.msg)
hp2 = p.hp; key(K.K_f); print("after F: hp", round(hp2, 1), "->", round(p.hp, 1), "kits", p.medkit_uses)
key(K.K_e)
# night with flashlight from hand height, facing several directions
p.facing = M.V(1, 0.2).normalize(); shot("06_night_side", 2)
p.facing = M.V(0, -1); shot("07_night_up", 2)

# ---- finish stage 1 quickly -> clear -> flight home -> house refills
g.add_points(100 - g.stage_earned); g.check_goal()
p.pos = M.V(g.cave); step(); key(K.K_RETURN); assert g.state == "boss"
p.facing = M.V(0, -1); shot("08_boss", 30)
g.boss.hp = 0; step(2); assert g.state == "clear", g.state
key(K.K_RETURN); assert g.state == "travel"
for _ in range(60 * 4):
    if g.state != "travel": break
    if abs((g.phases[g.phase_i][1] - g.timer) - 1.5) < 0.01: pygame.image.save(screen, f"{OUT}/09_flight_home.png")
    step()
print("after flight home:", g.state, "stage", g.stage_i + 1, "kits", p.medkit_uses, "vials", p.antivenom, "poison", p.poison)

# ---- stage 3: friend + hunters y-sorted, and Enter skips travel
g.stage_i = 2; g.start_house(); p.pos = M.V(M.HOUSE_DOOR); key(K.K_RETURN)
key(K.K_RETURN); key(K.K_RETURN)
pygame.image.save(screen, f"{OUT}/10_travel_europe_drivein.png")
key(K.K_RETURN); assert g.state == "field", g.state
key(K.K_n); step(3)
p.pos = g.friend.pos + (40, 0); step(); key(K.K_RETURN)
tr = next(t for t in g.traps if t.animal); p.pos = tr.pos + (100, 0); p.facing = M.V(-1, 0); step(60 * 4)
shot("11_europe_people")
print("frame avg %.1fms max %.1fms" % (1000 * sum(times) / len(times), 1000 * max(times)))
