import os, sys
os.environ["SDL_VIDEODRIVER"] = "dummy"
sys.path.insert(0, "/Users/ASUS/PycharmProjects/snakes_game")
import pygame, main as M
OUT = sys.argv[1]
pygame.init(); screen = pygame.display.set_mode((M.WIDTH, M.HEIGHT))
g = M.Game(screen); g.start_house(); p = g.player; K = pygame
def step(n=1):
    for _ in range(n): g.update(1/60); g.draw()
for st in M.STAGES:
    tot = sum(s["weight"] for s in st["species"])
    safe = sum(s["weight"] for s in st["species"] if s["bite"] in ("harmless", "constrict", "mild"))
    print(f"{st['title']}: {len(st['species'])} species, spawn chance non-dangerous {100*safe/tot:.0f}%  ",
          {k: sum(1 for s in st['species'] if s['bite'] == k) for k in M.BITES})
p.inventory |= {"boots", "bag", "hook", "book", "medkit", "antivenom"}; p.antivenom = 2; p.medkit_uses = 3
g.start_field(); g.handle_key(K.K_n); step(3)
cases = [("harmless", M.SPECIES_ASIA[0]), ("constrict", M.SPECIES_ASIA[1]), ("mild", M.SPECIES_ASIA[2]),
         ("hemo", M.SPECIES_ASIA[5]), ("neuro", M.SPECIES_ASIA[7])]
for kind, sp in cases:
    p.hp, p.poison, p.poison_kind, p.constrict = 300, 0, None, 0
    p.pos = M.V(700, 700); p.facing = M.V(1, 0)
    sn = M.Snake(sp, p.pos + (20, 0), bonus_ok=False); g.snakes.append(sn)
    g.handle_key(K.K_RETURN); step()
    sn.state, sn.strike_timer = "striking", 0.01; step(2)
    hp_after = p.hp
    x0 = M.V(p.pos)
    print(f"{kind:9s} {sp['name']:14s} dmg {300 - hp_after:5.1f} poison {p.poison:4.1f}s ({p.poison_kind}) "
          f"dps {p.poison_dps:.2f} constrict {p.constrict:.1f}s shout '{p.shout}'")
    pygame.image.save(screen, f"{OUT}/bite_{kind}.png")
    if kind == "constrict":
        e_before = p.held is not None
        g.handle_key(K.K_e); print("   E while wrapped -> still held:", p.held is not None, "|", g.msg)
        for _ in range(M.CONSTRICT_TAPS): g.handle_key(K.K_SPACE)
        print("   after", M.CONSTRICT_TAPS, "x SPACE: constrict", p.constrict, "|", g.msg)
    if kind == "mild":
        g.handle_key(K.K_v); print("   V on mild:", g.msg, "| vials", p.antivenom)
    if kind == "neuro":
        step(30); pygame.image.save(screen, f"{OUT}/bite_neuro_vision.png")
        g.handle_key(K.K_v); print("   V on neuro:", g.msg, "| poison", p.poison, p.poison_kind)
    g.handle_key(K.K_e); step()
# walking speed while poisoned (direct check)
for kind in ("hemo", "neuro", None):
    p.poison, p.poison_kind = (10, kind) if kind else (0, None)
    p.pos = M.V(1000, 900)
    keys = pygame.key.get_pressed
    pygame.key.get_pressed = lambda: type("K", (), {"__getitem__": lambda s, k: 1 if k == K.K_d else 0})()
    x0 = p.pos.x; p.move(1.0, g.world, ()); pygame.key.get_pressed = keys
    print(f"walk speed with {kind}: {p.pos.distance_to(M.V(x0, 900)):.0f} px/s")
# gallery of every species per stage, with book labels
for i, st in enumerate(M.STAGES):
    c = pygame.Surface((M.WIDTH, 260)); c.fill((196, 168, 120) if st["biome"] == "desert" else (96, 78, 54))
    for j, sp in enumerate(st["species"]):
        x = 70 + j * 120
        pose = M.SnakePose(M.wave_spine(M.V(x, 120), -1.57, sp["length"] * 0.8, 24, j, sp["width"] * 0.6, 2, 0.5), sp["width"])
        pose.draw(c, sp, 0.1, hood=sp.get("hood", False))
        M.tag(c, sp["name"], 13, M.WHITE, (x, 205), 200)
        M.tag(c, M.BITES[sp["bite"]]["label"], 12, (255, 210, 160), (x, 232), 200)
    pygame.image.save(c, f"{OUT}/species_{i+1}.png")
