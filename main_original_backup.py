"""
Snakes (נחשים) - playable prototype, Stage 1: Asia desert.

Run:  pip install pygame   then   python main.py
"""
import math
import random
import re
import sys

import pygame

# ---------------------------------------------------------------- tuning ---
WIDTH, HEIGHT = 1100, 700
FPS = 60
WORLD_W, WORLD_H = 2400, 1800

TARGET_POINTS = 100
# Design doc says 10 minutes of waiting; shortened so playtesting doesn't stall.
# Set to 600 for the "real" experience.
NIGHT_WAIT_SECONDS = 20

PLAYER_SPEED = 230
PLAYER_START_HP = 100
PLAYER_MAX_HP = 300            # buying health can go above 100 - the boss is meant for ~200 HP
BITE_ATTEMPT_CHANCE = 0.95     # design doc: 5% of snakes don't try to bite
STRIKE_WINDOW = 0.6            # seconds to pin the striking snake with SPACE
NON_VENOM_DAMAGE = 10
HEAL_COST = 10
HEAL_AMOUNT = 25
MAX_SNAKES = 14
EGG_BONUS_CHANCE = 0.02
EGG_BONUS_POINTS = 200
PICKUP_RANGE = 55

BOSS_HP = 200
BOSS_HIT = 20
BABY_HP = 20
BABY_HIT = 5
HOOK_DAMAGE = 10

# Stage 1 species. "weight" is spawn frequency, so rarer snakes have low weight.
SPECIES = [
    dict(name="נחש חולות", points=1, venom=0, weight=40, length=80, width=13,
         color=(222, 196, 140), pattern=(176, 140, 90), speed=55, horns=False),
    dict(name="עכן קטן", points=1, venom=15, weight=35, length=60, width=12,
         color=(196, 170, 120), pattern=(120, 95, 60), speed=35, horns=False),
    dict(name="עכן גדול", points=2, venom=25, weight=20, length=95, width=17,
         color=(170, 140, 95), pattern=(95, 70, 45), speed=30, horns=False),
    dict(name="עכן חרטומים", points=10, venom=35, weight=5, length=75, width=15,
         color=(210, 180, 150), pattern=(150, 105, 80), speed=40, horns=True),
]

SAND = (226, 200, 150)
DARK = (25, 20, 30)
WHITE = (245, 245, 240)
RED = (220, 60, 50)
GREEN = (80, 190, 90)
GOLD = (245, 200, 70)

# ------------------------------------------------------------- hebrew text ---
# pygame has no bidi support, so Hebrew renders backwards unless we flip it.
# Prefer python-bidi when installed; the fallback handles simple mixed lines.
try:
    from bidi.algorithm import get_display as _bidi
except ImportError:
    _bidi = None

_LTR_RUN = re.compile(r"[A-Za-z0-9%][A-Za-z0-9 .,:%/+\-]*[A-Za-z0-9%]|[A-Za-z0-9%]")


def heb(text):
    if not re.search(r"[֐-׿]", text):
        return text
    if _bidi:
        return _bidi(text)
    flipped = text[::-1]
    return _LTR_RUN.sub(lambda m: m.group(0)[::-1], flipped)


_fonts = {}


def font(size):
    if size not in _fonts:
        _fonts[size] = pygame.font.SysFont("arial,segoeui,tahoma,david,dejavusans", size, bold=True)
    return _fonts[size]


def draw_text(surf, text, size, color, pos, align="topleft", shadow=True):
    img = font(size).render(heb(text), True, color)
    rect = img.get_rect(**{align: pos})
    if shadow:
        surf.blit(font(size).render(heb(text), True, (0, 0, 0)), rect.move(2, 2))
    surf.blit(img, rect)
    return rect


# ------------------------------------------------------------------ drawing ---
def draw_snake(surf, head, heading, t, length, width, color, pattern, horns=False, wiggle=True):
    n = max(5, int(length / (width * 0.55)))
    spacing = length / n
    d = pygame.Vector2(math.cos(heading), math.sin(heading))
    perp = pygame.Vector2(-d.y, d.x)
    pts = []
    for i in range(n):
        amp = width * 0.9 * (i / n) if wiggle else 0
        pts.append(head - d * i * spacing + perp * math.sin(t * 6 - i * 0.7) * amp)
    for i in reversed(range(1, n)):
        r = width / 2 * (1 - 0.65 * i / n)
        pygame.draw.circle(surf, pattern if i % 3 == 1 else color, pts[i], max(2, r))
    pygame.draw.circle(surf, color, pts[0], width * 0.62)
    for side in (-1, 1):
        eye = pts[0] + d * width * 0.25 + perp * side * width * 0.3
        pygame.draw.circle(surf, (20, 20, 20), eye, max(2, width * 0.12))
        if horns:
            base = pts[0] + perp * side * width * 0.35
            pygame.draw.line(surf, pattern, base, base + d * width * 0.2 + perp * side * width * 0.45, 3)


# ----------------------------------------------------------------- entities ---
class Player:
    def __init__(self, x, y):
        self.pos = pygame.Vector2(x, y)
        self.hp = PLAYER_START_HP
        self.points = 0
        self.inventory = set()
        self.held = None
        self.facing = pygame.Vector2(1, 0)
        self.attack_cd = 0.0
        self.swing = 0.0
        self.hurt_flash = 0.0
        self.caught = []

    def move(self, dt, bounds):
        keys = pygame.key.get_pressed()
        v = pygame.Vector2(keys[pygame.K_d] - keys[pygame.K_a], keys[pygame.K_s] - keys[pygame.K_w])
        if v.length_squared():
            v = v.normalize()
        self.pos += v * PLAYER_SPEED * dt
        self.pos.x = max(bounds.left + 15, min(bounds.right - 15, self.pos.x))
        self.pos.y = max(bounds.top + 15, min(bounds.bottom - 15, self.pos.y))
        self.attack_cd = max(0, self.attack_cd - dt)
        self.swing = max(0, self.swing - dt)
        self.hurt_flash = max(0, self.hurt_flash - dt)

    def aim_at(self, screen_pos, mouse):
        v = pygame.Vector2(mouse) - screen_pos
        if v.length_squared() > 4:
            self.facing = v.normalize()

    def hurt(self, amount):
        self.hp -= amount
        self.hurt_flash = 0.35

    def draw(self, surf, sp):
        col = (255, 120, 110) if self.hurt_flash > 0 else (60, 110, 200)
        pygame.draw.circle(surf, (0, 0, 0), sp + (2, 3), 16)
        pygame.draw.circle(surf, col, sp, 16)
        pygame.draw.circle(surf, (240, 205, 170), sp + self.facing * 7, 8)  # head shows where you look
        if "hook" in self.inventory:
            tip = sp + self.facing * 34
            pygame.draw.line(surf, (90, 90, 95), sp + self.facing * 12, tip, 3)
            pygame.draw.line(surf, (90, 90, 95), tip, tip + self.facing.rotate(90) * 7, 3)
        if self.swing > 0:
            a = math.atan2(self.facing.y, self.facing.x)
            rect = pygame.Rect(0, 0, 150, 150)
            rect.center = sp
            pygame.draw.arc(surf, WHITE, rect, -a - 0.9, -a + 0.9, 4)


class Snake:
    def __init__(self, species, pos):
        self.sp = species
        self.pos = pygame.Vector2(pos)
        self.heading = random.uniform(0, math.tau)
        self.t = random.uniform(0, 10)
        self.turn_timer = 0.0
        self.state = "wander"
        self.strike_timer = 0.0
        self.has_eggs = random.random() < EGG_BONUS_CHANCE
        # Design doc: every snake has 50-100 HP. Unused in stage 1, kept for later combat.
        self.hp = random.randint(50, 100)

    def update(self, dt, bounds):
        self.t += dt
        # Egg-guarding mothers stay on the nest, which makes them findable but tense.
        if self.state != "wander" or self.has_eggs:
            return
        self.turn_timer -= dt
        if self.turn_timer <= 0:
            self.heading += random.uniform(-1.3, 1.3)
            self.turn_timer = random.uniform(0.8, 2.5)
        self.pos += pygame.Vector2(math.cos(self.heading), math.sin(self.heading)) * self.sp["speed"] * dt
        if not bounds.inflate(-60, -60).collidepoint(self.pos):
            self.heading += math.pi
            self.pos.x = max(bounds.left + 31, min(bounds.right - 31, self.pos.x))
            self.pos.y = max(bounds.top + 31, min(bounds.bottom - 31, self.pos.y))

    def draw(self, surf, cam):
        head = self.pos - cam
        if self.has_eggs:
            for i in range(5):
                pygame.draw.ellipse(surf, (250, 248, 235), (head.x - 30 + i * 11, head.y + 18, 10, 13))
        lunge = 0
        if self.state == "striking":
            lunge = math.sin(self.t * 30) * 6
        h = head + pygame.Vector2(math.cos(self.heading), math.sin(self.heading)) * lunge
        draw_snake(surf, h, self.heading, self.t, self.sp["length"], self.sp["width"],
                   self.sp["color"], self.sp["pattern"], self.sp["horns"],
                   wiggle=self.state == "wander")


class MotherSnake:
    """Boss: approaches, telegraphs with a shake, then lunges in a straight line."""

    def __init__(self, pos):
        self.pos = pygame.Vector2(pos)
        self.hp = BOSS_HP
        self.heading = math.pi / 2
        self.t = 0.0
        self.state = "approach"
        self.timer = 2.0
        self.lunge_dir = pygame.Vector2()
        self.hit_cd = 0.0
        self.flash = 0.0

    def update(self, dt, player, arena):
        self.t += dt
        self.timer -= dt
        self.hit_cd = max(0, self.hit_cd - dt)
        self.flash = max(0, self.flash - dt)
        to_p = player.pos - self.pos
        if self.state == "approach":
            if to_p.length_squared():
                self.heading = math.atan2(to_p.y, to_p.x)
                self.pos += to_p.normalize() * 60 * dt
            if self.timer <= 0:
                self.state, self.timer = "windup", 0.7
        elif self.state == "windup":
            if to_p.length_squared():
                self.lunge_dir = to_p.normalize()
                self.heading = math.atan2(to_p.y, to_p.x)
            if self.timer <= 0:
                self.state, self.timer = "lunge", 0.45
        elif self.state == "lunge":
            self.pos += self.lunge_dir * 520 * dt
            if self.timer <= 0:
                self.state, self.timer = "recover", 0.9
        elif self.state == "recover" and self.timer <= 0:
            self.state, self.timer = "approach", random.uniform(1.5, 2.6)
        self.pos.x = max(arena.left + 40, min(arena.right - 40, self.pos.x))
        self.pos.y = max(arena.top + 40, min(arena.bottom - 40, self.pos.y))
        if self.pos.distance_to(player.pos) < 46 and self.hit_cd <= 0:
            player.hurt(BOSS_HIT)
            self.hit_cd = 1.0

    def draw(self, surf):
        shake = pygame.Vector2(random.uniform(-4, 4), random.uniform(-4, 4)) if self.state == "windup" else (0, 0)
        col = (255, 255, 255) if self.flash > 0 else (95, 110, 55)
        draw_snake(surf, self.pos + shake, self.heading, self.t, 230, 38, col, (60, 70, 30))
        crown = self.pos + shake - (0, 34)
        pygame.draw.polygon(surf, GOLD, [crown + (-14, 8), crown + (-14, -6), crown + (-7, 2),
                                         crown + (0, -10), crown + (7, 2), crown + (14, -6), crown + (14, 8)])


class BabySnake:
    def __init__(self, pos):
        self.pos = pygame.Vector2(pos)
        self.hp = BABY_HP
        self.heading = 0.0
        self.t = random.uniform(0, 5)
        self.hit_cd = 0.0

    def update(self, dt, player):
        self.t += dt
        self.hit_cd = max(0, self.hit_cd - dt)
        to_p = player.pos - self.pos
        if to_p.length_squared() > 1:
            self.heading = math.atan2(to_p.y, to_p.x)
            self.pos += to_p.normalize() * 85 * dt
        if to_p.length() < 26 and self.hit_cd <= 0:
            player.hurt(BABY_HIT)
            self.hit_cd = 1.0

    def draw(self, surf):
        draw_snake(surf, self.pos, self.heading, self.t, 45, 10, (130, 145, 75), (80, 90, 40))


# --------------------------------------------------------------------- game ---
HOUSE_ITEMS = {
    "boots": dict(label="נעלי טיולים", pos=(210, 210), required=True),
    "bag": dict(label="שק לנחשים", pos=(250, 520), required=True),
    "hook": dict(label="מקל נחשים", pos=(830, 520), required=True),
    "book": dict(label="ספר זיהוי נחשים", pos=(900, 170), required=False),
}
HOUSE_DOOR = pygame.Vector2(550, 640)


class Game:
    def __init__(self, screen):
        self.screen = screen
        self.clock = pygame.time.Clock()
        self.darkness = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self.reset()

    # ---------------------------------------------------------------- setup
    def reset(self):
        self.state = "house"
        self.player = Player(550, 420)
        self.items_left = set(HOUSE_ITEMS)
        self.msg, self.msg_timer = "התארגנו לטיול! אספו ציוד עם Enter", 5.0
        self.snakes = []
        self.cave = None
        self.timer = 0.0

    def say(self, text, secs=3.0):
        self.msg, self.msg_timer = text, secs

    def start_desert(self):
        self.state = "desert"
        self.world = pygame.Rect(0, 0, WORLD_W, WORLD_H)
        self.player.pos = pygame.Vector2(300, 300)
        self.car_pos = pygame.Vector2(220, 260)
        self.day_left = NIGHT_WAIT_SECONDS
        self.night = False
        self.snakes = []
        self.cave = None
        self.bg = self.build_desert_bg()
        self.cam = self.camera()
        self.say("הגענו למדבר. מחכים ללילה - אז הנחשים יוצאים", 5)

    def build_desert_bg(self):
        rng = random.Random(7)  # fixed seed so the map is the same every playthrough
        bg = pygame.Surface((WORLD_W, WORLD_H))
        bg.fill(SAND)
        for _ in range(140):
            w = rng.randint(120, 380)
            pygame.draw.ellipse(bg, (236, 214, 168), (rng.randint(0, WORLD_W), rng.randint(0, WORLD_H), w, w // 3))
        for _ in range(90):
            x, y, r = rng.randint(0, WORLD_W), rng.randint(0, WORLD_H), rng.randint(10, 34)
            pygame.draw.ellipse(bg, (140, 128, 112), (x, y, r * 2, int(r * 1.4)))
            pygame.draw.ellipse(bg, (165, 152, 134), (x + 4, y + 2, r * 1.3, r * 0.8))
        for _ in range(60):
            x, y = rng.randint(0, WORLD_W), rng.randint(0, WORLD_H)
            for _ in range(5):
                pygame.draw.circle(bg, (120, 140, 70), (x + rng.randint(-12, 12), y + rng.randint(-8, 8)), rng.randint(5, 10))
        return bg

    def start_boss(self):
        self.state = "boss"
        self.arena = pygame.Rect(60, 90, WIDTH - 120, HEIGHT - 150)
        self.player.pos = pygame.Vector2(WIDTH / 2, HEIGHT - 110)
        self.player.held = None
        self.mother = MotherSnake((WIDTH / 2, 200))
        self.babies = [BabySnake((WIDTH / 2 + math.cos(a) * 120, 220 + math.sin(a) * 60))
                       for a in (0.3, 1.6, 2.9, 4.4)]
        self.say("אמא הנחשה הגדולה! רווח = מכה עם המקל", 5)

    def spawn_snake(self):
        for _ in range(30):
            pos = pygame.Vector2(random.uniform(80, WORLD_W - 80), random.uniform(80, WORLD_H - 80))
            if pos.distance_to(self.player.pos) > 350:
                sp = random.choices(SPECIES, weights=[s["weight"] for s in SPECIES])[0]
                self.snakes.append(Snake(sp, pos))
                return

    # --------------------------------------------------------------- events
    def handle_key(self, key):
        if key == pygame.K_ESCAPE:
            pygame.event.post(pygame.event.Event(pygame.QUIT))
        if self.state in ("dead", "won"):
            if key == pygame.K_r:
                self.reset()
            return
        if key == pygame.K_h:
            self.buy_health()
        if self.state == "house" and key == pygame.K_RETURN:
            self.house_interact()
        elif self.state == "desert":
            self.desert_key(key)
        elif self.state == "boss" and key == pygame.K_SPACE:
            self.hook_attack()

    def buy_health(self):
        p = self.player
        if p.points < HEAL_COST:
            self.say(f"צריך {HEAL_COST} נקודות כדי לקנות חיים")
        elif p.hp >= PLAYER_MAX_HP:
            self.say("החיים כבר במקסימום")
        else:
            p.points -= HEAL_COST
            p.hp = min(PLAYER_MAX_HP, p.hp + HEAL_AMOUNT)
            self.say(f"+{HEAL_AMOUNT} חיים")

    def house_interact(self):
        p = self.player
        for key in list(self.items_left):
            if p.pos.distance_to(HOUSE_ITEMS[key]["pos"]) < 60:
                self.items_left.discard(key)
                p.inventory.add(key)
                self.say(f"לקחת: {HOUSE_ITEMS[key]['label']}")
                return
        if p.pos.distance_to(HOUSE_DOOR) < 70:
            missing = [HOUSE_ITEMS[k]["label"] for k in HOUSE_ITEMS
                       if HOUSE_ITEMS[k]["required"] and k not in p.inventory]
            if missing:
                self.say("חסר: " + ", ".join(missing))
            else:
                if "book" not in p.inventory:
                    self.say("יוצאים בלי ספר - לא תדעו איזה נחש מצאתם")
                self.state, self.timer = "drive", 2.5

    def desert_key(self, key):
        p = self.player
        if key == pygame.K_n and not self.night:
            self.day_left = 0  # dev shortcut for testing
        if key == pygame.K_RETURN:
            if p.held:
                if p.held.state == "striking":
                    return
                p.held.state = "wander"
                p.held.pos = p.pos + p.facing * 60
                p.held = None
                self.say("שחררתם את הנחש")
            elif self.cave and p.pos.distance_to(self.cave) < 80:
                self.start_boss()
            else:
                self.try_pickup()
        elif key == pygame.K_e:
            if not p.held:
                self.say("צריך קודם להרים נחש עם Enter")
            elif p.held.state == "striking":
                self.say("רגע! הנחש עדיין מנסה להכיש")
            else:
                self.bag_snake()
        elif key == pygame.K_SPACE and p.held and p.held.state == "striking":
            p.held.state = "held"
            self.say("הצמדתם את הראש עם המקל - לא הוכשתם!")

    def try_pickup(self):
        p = self.player
        near = [s for s in self.snakes if s.pos.distance_to(p.pos) < PICKUP_RANGE]
        if not near:
            self.say("אין נחש קרוב")
            return
        s = min(near, key=lambda s: s.pos.distance_to(p.pos))
        p.held = s
        if random.random() < BITE_ATTEMPT_CHANCE:
            s.state, s.strike_timer = "striking", STRIKE_WINDOW
            self.say("הנחש מנסה להכיש! מהר - רווח!", 1.5)
        else:
            s.state = "held"
            self.say("מזל! הנחש רגוע ולא מנסה להכיש")

    def bag_snake(self):
        p = self.player
        s = p.held
        p.held = None
        self.snakes.remove(s)
        gained = s.sp["points"] + (EGG_BONUS_POINTS if s.has_eggs else 0)
        p.points += gained
        name = s.sp["name"] if "book" in p.inventory else "נחש לא מזוהה"
        p.caught.append(s.sp["name"])
        extra = " + בונוס ביצים!" if s.has_eggs else ""
        self.say(f"{name} בשק! +{gained}{extra}")
        if p.points >= TARGET_POINTS and not self.cave:
            self.cave = pygame.Vector2(WORLD_W - 260, WORLD_H - 240)
            self.say("100 נקודות! נפתחה מערה - עקבו אחרי החץ", 6)

    def hook_attack(self):
        p = self.player
        if p.attack_cd > 0:
            return
        p.attack_cd, p.swing = 0.35, 0.15
        targets = [self.mother] + self.babies
        for e in targets:
            v = e.pos - p.pos
            reach = 95 if e is self.mother else 75
            if v.length() < reach and abs((p.facing.angle_to(v) + 180) % 360 - 180) < 55:
                e.hp -= HOOK_DAMAGE
                e.pos += v.normalize() * (10 if e is self.mother else 35)
                if e is self.mother:
                    e.flash = 0.12
        self.babies = [b for b in self.babies if b.hp > 0]

    # --------------------------------------------------------------- update
    def update(self, dt):
        self.msg_timer = max(0, self.msg_timer - dt)
        p = self.player
        if self.state == "house":
            p.move(dt, pygame.Rect(80, 80, 940, 590))
            p.aim_at(p.pos, pygame.mouse.get_pos())
        elif self.state == "drive":
            self.timer -= dt
            if self.timer <= 0:
                self.start_desert()
        elif self.state == "desert":
            self.update_desert(dt)
        elif self.state == "boss":
            p.move(dt, self.arena)
            p.aim_at(p.pos, pygame.mouse.get_pos())
            self.mother.update(dt, p, self.arena)
            for b in self.babies:
                b.update(dt, p)
            if self.mother.hp <= 0:
                self.state = "won"
        if p.hp <= 0 and self.state not in ("dead", "won"):
            self.state = "dead"

    def update_desert(self, dt):
        p = self.player
        p.move(dt, self.world)
        self.cam = self.camera()
        p.aim_at(p.pos - self.cam, pygame.mouse.get_pos())
        if not self.night:
            self.day_left -= dt
            if self.day_left <= 0:
                self.night = True
                for _ in range(10):
                    self.spawn_snake()
                self.say("לילה! הנחשים יצאו. חפשו עם הפנס (העכבר)", 5)
            return
        if len(self.snakes) < MAX_SNAKES and random.random() < dt * 0.4:
            self.spawn_snake()
        for s in self.snakes:
            s.update(dt, self.world)
        if p.held:
            s = p.held
            s.pos = p.pos + p.facing * 30
            s.heading = math.atan2(p.facing.y, p.facing.x)
            if s.state == "striking":
                s.strike_timer -= dt
                if s.strike_timer <= 0:
                    dmg = s.sp["venom"] or NON_VENOM_DAMAGE
                    p.hurt(dmg)
                    s.state = "held"
                    self.say(f"אאוץ'! הוכשתם -{dmg} חיים. עכשיו E לשק")

    def camera(self):
        c = self.player.pos - (WIDTH / 2, HEIGHT / 2)
        return pygame.Vector2(max(0, min(WORLD_W - WIDTH, c.x)), max(0, min(WORLD_H - HEIGHT, c.y)))

    # ----------------------------------------------------------------- draw
    def draw(self):
        s = self.screen
        {"house": self.draw_house, "drive": self.draw_drive, "desert": self.draw_desert,
         "boss": self.draw_boss, "dead": self.draw_end, "won": self.draw_end}[self.state]()
        if self.state in ("house", "desert", "boss"):
            self.draw_hud()
        if self.msg_timer > 0 and self.state not in ("dead", "won"):
            draw_text(s, self.msg, 24, GOLD, (WIDTH / 2, HEIGHT - 40), "center")
        pygame.display.flip()

    def draw_house(self):
        s = self.screen
        s.fill((70, 50, 40))
        pygame.draw.rect(s, (190, 150, 110), (80, 80, 940, 590))
        for x in range(80, 1020, 47):
            pygame.draw.line(s, (170, 130, 95), (x, 80), (x, 670))
        pygame.draw.rect(s, (110, 80, 140), (110, 100, 170, 70))   # bed
        pygame.draw.rect(s, (130, 90, 60), (450, 260, 200, 110))   # table
        pygame.draw.rect(s, (60, 140, 200), (700, 100, 140, 80))   # aquarium for future pet snakes
        pygame.draw.rect(s, (30, 30, 30), (700, 100, 140, 80), 3)
        draw_text(s, "אקווריום - בקרוב", 16, WHITE, (770, 190), "midtop")
        pygame.draw.rect(s, (40, 30, 25), (HOUSE_DOOR.x - 50, 655, 100, 20))
        draw_text(s, "דלת - לאוטו", 18, WHITE, (HOUSE_DOOR.x, 625), "center")
        for key in self.items_left:
            it = HOUSE_ITEMS[key]
            x, y = it["pos"]
            pygame.draw.rect(s, GOLD if it["required"] else (150, 220, 255), (x - 18, y - 18, 36, 36), border_radius=6)
            draw_text(s, it["label"], 16, WHITE, (x, y + 24), "midtop")
        self.player.draw(s, self.player.pos)

    def draw_drive(self):
        s = self.screen
        s.fill((240, 170, 90))
        pygame.draw.rect(s, (60, 60, 65), (0, 420, WIDTH, 140))
        off = (2.5 - self.timer) * 600
        for x in range(-200, WIDTH + 200, 120):
            pygame.draw.rect(s, WHITE, ((x - off) % (WIDTH + 200) - 100, 485, 60, 8))
        pygame.draw.rect(s, (200, 50, 40), (420, 380, 220, 70), border_radius=14)
        pygame.draw.rect(s, (150, 200, 230), (470, 390, 110, 28), border_radius=6)
        for wx in (465, 600):
            pygame.draw.circle(s, (20, 20, 20), (wx, 452), 22)
        draw_text(s, "נוסעים למדבר באסיה...", 40, WHITE, (WIDTH / 2, 200), "center")

    def draw_desert(self):
        s, p, cam = self.screen, self.player, self.cam
        s.blit(self.bg, -cam)
        car = self.car_pos - cam
        pygame.draw.rect(s, (200, 50, 40), (car.x - 50, car.y - 25, 100, 50), border_radius=10)
        if self.cave:
            c = self.cave - cam
            pygame.draw.ellipse(s, (110, 95, 80), (c.x - 110, c.y - 70, 220, 140))
            pygame.draw.ellipse(s, (15, 10, 10), (c.x - 50, c.y - 20, 100, 70))
        for sn in self.snakes:
            if sn is not p.held:
                sn.draw(s, cam)
        psp = p.pos - cam
        p.draw(s, psp)
        if p.held:
            p.held.draw(s, cam)

        if not self.night:
            progress = 1 - self.day_left / NIGHT_WAIT_SECONDS
            self.darkness.fill((60, 20, 70, int(170 * progress)))
            s.blit(self.darkness, (0, 0))
        else:
            self.draw_flashlight(psp)
            # Faint eye glints hint at snakes outside the beam - keeps the "surprise" without being unfair.
            for sn in self.snakes:
                e = sn.pos - cam
                if 0 < e.x < WIDTH and 0 < e.y < HEIGHT and sn.pos.distance_to(p.pos) < 450:
                    pygame.draw.circle(s, (255, 230, 120), e, 2)
        for sn in self.snakes:
            d = sn.pos.distance_to(p.pos)
            if d < 140 and sn is not p.held:
                label = sn.sp["name"] if "book" in p.inventory else "?"
                draw_text(s, label, 16, WHITE, sn.pos - cam - (0, 30), "center")
        if p.held and p.held.state == "striking":
            draw_text(s, "!", 60, RED, psp - (0, 60), "center")
            bar = p.held.strike_timer / STRIKE_WINDOW
            pygame.draw.rect(s, RED, (psp.x - 40, psp.y - 30, 80 * bar, 7))
        if self.cave:
            self.draw_cave_arrow(psp)

    def draw_flashlight(self, origin):
        d = self.darkness
        d.fill((5, 5, 25, 238))
        a = math.atan2(self.player.facing.y, self.player.facing.x)
        # Two cones: a wider dim one for a soft edge, then the bright core punched fully clear.
        for spread, rng, alpha in ((0.62, 380, 150), (0.42, 340, 0)):
            pts = [origin] + [origin + pygame.Vector2(math.cos(a + t), math.sin(a + t)) * rng
                              for t in [-spread + i * spread / 6 for i in range(13)]]
            pygame.draw.polygon(d, (5, 5, 25, alpha), pts)
        pygame.draw.circle(d, (5, 5, 25, 120), origin, 70)
        self.screen.blit(d, (0, 0))

    def draw_cave_arrow(self, psp):
        v = self.cave - self.player.pos
        if v.length() < 250:
            draw_text(self.screen, "מערה - Enter", 22, GOLD, self.cave - self.cam - (0, 90), "center")
            return
        v = v.normalize()
        tip = psp + v * 80
        pygame.draw.polygon(self.screen, GOLD, [tip, tip - v * 22 + v.rotate(90) * 11, tip - v * 22 - v.rotate(90) * 11])

    def draw_boss(self):
        s = self.screen
        s.fill((30, 22, 18))
        pygame.draw.rect(s, (70, 55, 45), self.arena, border_radius=40)
        for b in self.babies:
            b.draw(s)
        self.mother.draw(s)
        self.player.draw(s, self.player.pos)
        w = 400
        pygame.draw.rect(s, (60, 0, 0), (WIDTH / 2 - w / 2, 60, w, 16))
        pygame.draw.rect(s, RED, (WIDTH / 2 - w / 2, 60, w * max(0, self.mother.hp) / BOSS_HP, 16))
        draw_text(s, "אמא הנחשה הגדולה", 20, WHITE, (WIDTH / 2, 56), "midbottom")

    def draw_hud(self):
        s, p = self.screen, self.player
        pygame.draw.rect(s, (40, 0, 0), (20, 16, 220, 20))
        pygame.draw.rect(s, GREEN if p.hp > 40 else RED, (20, 16, 220 * min(p.hp, PLAYER_MAX_HP) / PLAYER_MAX_HP, 20))
        draw_text(s, f"HP {max(0, p.hp)}", 18, WHITE, (26, 16))
        draw_text(s, f"נקודות: {p.points} / {TARGET_POINTS}", 22, GOLD, (WIDTH - 20, 14), "topright")
        if self.state == "desert":
            status = "לילה" if self.night else f"ללילה: {max(0, int(self.day_left))} שניות"
            draw_text(s, status, 20, WHITE, (WIDTH - 20, 44), "topright")
            if p.caught:
                draw_text(s, f"בשק: {len(p.caught)}", 18, WHITE, (WIDTH - 20, 72), "topright")
        help_line = {
            "house": "WASD - תזוזה | עכבר - מבט | Enter - לקחת",
            "desert": "Enter - להרים/לשחרר | E - לשק | רווח - להצמיד | H - לקנות חיים",
            "boss": "רווח - מכה | H - לקנות חיים",
        }[self.state]
        draw_text(s, help_line, 16, (220, 220, 220), (20, 44))

    def draw_end(self):
        s, p = self.screen, self.player
        s.fill(DARK)
        if self.state == "won":
            draw_text(s, "ניצחתם את אמא הנחשה הגדולה!", 44, GOLD, (WIDTH / 2, 200), "center")
            draw_text(s, "שלב 1 הושלם. הבא בתור: אפריקה - ביער", 26, WHITE, (WIDTH / 2, 270), "center")
        else:
            draw_text(s, "החיים נגמרו...", 48, RED, (WIDTH / 2, 220), "center")
        draw_text(s, f"נחשים שנתפסו: {len(p.caught)}", 24, WHITE, (WIDTH / 2, 340), "center")
        draw_text(s, "R - לשחק שוב | Esc - יציאה", 22, WHITE, (WIDTH / 2, 420), "center")

    # ----------------------------------------------------------------- loop
    def run(self):
        while True:
            dt = min(self.clock.tick(FPS) / 1000, 0.05)
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    return
                if ev.type == pygame.KEYDOWN:
                    self.handle_key(ev.key)
            self.update(dt)
            self.draw()


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Snakes - Stage 1: Asia")
    Game(screen).run()
    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
