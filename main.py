"""
Snakes (נחשים) - playable prototype of all 4 stages from the design doc ("game basics"):
  1. Asia desert (boss: Big Mother Snake)   2. Africa forest (snakes drop from trees)
  3. Europe forest (hunters' traps, a friend joins)   4. America desert (rarest snake, boss: the Great Bull)

Run:  pip install pygame   then   python main.py

All art is procedural (no image files): textures are built once at startup from
layered noise, and lighting is done with alpha overlays (dusk tint, flashlight
cone, cave light shaft, vignette).
Sound is procedural too (sound.py): effects, ambience and a music track per scene are synthesized
at startup. Esc opens the settings menu (volumes, language, exit - saved to settings.json); M mutes.
Languages: Hebrew (the text in this file) and English (lang_en.py, applied when text is drawn - see lang.py).
Tab on the name / title screen switches language; SNAKES_LANG=en python main.py starts in English.
"""
import json
import math
import os
import random
import re
import sys
from collections import deque
from functools import lru_cache

import pygame
import pygame.gfxdraw as gfx

from lang import rtl, set_lang, tr
from sound import SLIDERS, Audio

V = pygame.Vector2

# ---------------------------------------------------------------- tuning ---
WIDTH, HEIGHT = 1100, 700
FPS = 60
WORLD_W, WORLD_H = 2400, 1800

TARGET_POINTS = 100
# Design doc says 10 minutes of waiting; shortened so playtesting doesn't stall.
# Set to 600 for the "real" experience.
NIGHT_WAIT_SECONDS = 20

# Secret stage skip (not shown anywhere in the game): hold Ctrl + Shift and press S.
SECRET_SKIP_KEY = pygame.K_s


def layout_free_key(ev):
    """The key as if the keyboard were English: with a Hebrew (or any other) layout active, the letter
    keys send Hebrew keycodes, so W/A/S/D, M, E... would do nothing. Letter keys are read by their
    physical position (scancode) instead, which doesn't change with the layout."""
    sc = getattr(ev, "scancode", 0)
    if pygame.KSCAN_A <= sc <= pygame.KSCAN_Z:
        return pygame.K_a + (sc - pygame.KSCAN_A)
    return ev.key


def key_held(keys, key, scan):
    """Held-key check that also works with a non-English layout (checks the physical key too)."""
    if keys[key]:
        return True
    # pygame's ScancodeWrapper maps keycodes through the current layout; read its raw scancode slot too
    return isinstance(keys, tuple) and bool(tuple.__getitem__(keys, scan))
SECRET_SKIP_MODS = pygame.KMOD_CTRL | pygame.KMOD_SHIFT

PLAYER_SPEED = 230
PLAYER_START_HP = 100
PLAYER_MAX_HP = 600            # buying health can go above 100 - the bull is meant for ~500 HP
BITE_ATTEMPT_CHANCE = 0.95     # design doc: 5% of snakes don't try to bite
STRIKE_WINDOW = 0.6            # seconds to pin the striking snake with SPACE
# Bite types: what actually happens to you depends on the snake, not just "venom yes/no".
#   harmless  - non-venomous: a painful scratch, nothing more
#   constrict - boas / pythons / kingsnakes: no venom, but it coils around your arm - mash SPACE to get free
#   mild      - rear-fanged, weak venom: local swelling that wears off by itself (no antivenom needed)
#   hemo      - vipers / rattlesnakes: venom destroys tissue - swelling, you limp, HP drains; antivenom stops it
#   neuro     - mambas / cobras / coral snakes: venom hits the nerves - blurred vision, shaky aim, fast HP drain
BITES = {
    "harmless": dict(label="לא ארסי", dmg=4),
    "constrict": dict(label="חונק, לא ארסי", dmg=3),
    "mild": dict(label="ארס חלש", dmg=5),
    "hemo": dict(label="ארס דם ורקמות", dmg=None),      # damage = the species' venom value
    "neuro": dict(label="ארס עצבי", dmg=None),
}
CONSTRICT_SECONDS = 3.0        # how long a constrictor squeezes if you don't break free
CONSTRICT_TAPS = 4             # SPACE presses to unwind it
CONSTRICT_DPS = 3.0
MILD_SECS, MILD_DPS = 8.0, 0.6
HEAL_COST = 10
HEAL_AMOUNT = 25
MEDKIT_HEAL = 40               # first-aid kit (F): instant heal, limited uses, refilled at home
MEDKIT_USES = 3
ANTIVENOM_DOSES = 2            # antivenom (V): stops venom poisoning, refilled at home
POISON_DPS = 2.0               # HP lost per second while poisoned, for a venom-25 snake
POISON_MIN_SECS = 12
MAX_SNAKES = 14
BONUS_CHANCE = 0.025           # design doc: eggs / mating / eating prey are very rare, worth 200
BONUS_POINTS = 200
MAX_CRITTERS = 6
PET_FEED_POINTS = 5
TRAP_DAMAGE = 15
HUNTER_TIME = 10               # seconds to free a trapped animal before the hunters arrive
CAGE_SECONDS = 4
CAGE_PENALTY = 10
BULL_HP = 300
BULL_HIT = 50                  # design doc
PICKUP_RANGE = 55

BOSS_HP = 200
BOSS_HIT = 20
BABY_HP = 20
BABY_HIT = 5
HOOK_DAMAGE = 10

SAND = (226, 200, 150)
FOOD_NAMES = {"rodent": "מכרסמים", "frog": "צפרדעים", "snake": "נחשים אחרים"}


def S(name, points, venom, weight, length, width, color, pattern, accent, speed, kind, **extra):
    """Snake species. weight = spawn frequency (rare = low). kind = body pattern:
    racer (stripes) / viper (blotches) / plain / bands. diet is what it eats as a pet."""
    d = dict(name=name, points=points, venom=venom, weight=weight, length=length, width=width, color=color,
             pattern=pattern, accent=accent, speed=speed, kind=kind, horns=False, zigzag=False,
             arboreal=False, diet="rodent", bite="harmless" if venom == 0 else "hemo")
    d.update(extra)
    return d


# Points follow the design doc: 1 common, 2 rarer, 10 really rare, 100 the rarest snake in the world.
# Species are real animals of each region (researched), with a realistic mix of harmless and venomous ones.
SPECIES_ASIA = [        # Middle-East / Negev desert. Harmless and mildly venomous snakes are the majority.
    S("זעמן שחור", 1, 0, 26, 140, 13, (40, 36, 38), (40, 36, 38), (110, 104, 108), 85, "plain", head="racer"),
    S("חנק מצוי", 1, 0, 24, 55, 17, (206, 172, 122), (112, 80, 50), (232, 212, 176), 20, "viper", head="racer",
      bite="constrict"),
    S("נחש חולות", 1, 4, 22, 80, 13, (214, 190, 140), (150, 116, 72), (242, 228, 192), 55, "racer", bite="mild"),
    S("עכן קטן", 1, 15, 16, 60, 12, (192, 164, 116), (112, 84, 54), (236, 220, 186), 35, "viper", zigzag=True),
    S("עכן גדול", 2, 25, 10, 95, 17, (168, 136, 92), (92, 66, 42), (222, 202, 160), 30, "viper", zigzag=True),
    S("צפע ארץ-ישראלי", 2, 30, 10, 110, 20, (178, 152, 112), (96, 70, 48), (226, 206, 168), 28, "viper",
      zigzag=True),
    S("עכן חרטומים", 10, 35, 4, 75, 15, (216, 186, 148), (162, 122, 92), (240, 222, 196), 40, "viper", horns=True),
    S("פתן שחור", 10, 40, 3, 100, 15, (26, 24, 28), (26, 24, 28), (80, 76, 84), 55, "plain", head="racer",
      bite="neuro"),
    S("שרף עין גדי", 10, 45, 2, 60, 9, (34, 30, 32), (34, 30, 32), (90, 84, 88), 40, "plain", head="racer"),
]
SPECIES_AFRICA = [      # West / Central African rainforest
    S("פיתון מלכותי", 1, 0, 26, 95, 20, (118, 88, 50), (44, 32, 22), (190, 160, 100), 22, "viper", head="racer",
      bite="constrict"),
    S("נחש שיחים ירוק", 1, 0, 24, 90, 9, (112, 192, 72), (80, 150, 52), (200, 230, 150), 90, "plain",
      arboreal=True, diet="frog"),
    S("בומסלנג", 2, 35, 16, 105, 11, (112, 142, 70), (70, 92, 42), (170, 190, 110), 70, "plain",
      arboreal=True, diet="frog"),
    S("צפע שיחים", 2, 30, 14, 55, 13, (124, 170, 62), (72, 112, 40), (196, 220, 120), 30, "viper",
      arboreal=True, diet="frog"),
    S("פתן גבוני", 2, 40, 14, 100, 22, (178, 150, 112), (86, 62, 46), (222, 202, 170), 22, "viper", zigzag=True),
    S("קוברת יער", 2, 40, 10, 140, 15, (42, 36, 32), (42, 36, 32), (200, 180, 140), 60, "plain", head="racer",
      bite="neuro", hood=True),
    S("ממבה ירוקה", 10, 45, 5, 125, 11, (88, 172, 64), (60, 130, 46), (170, 220, 120), 85, "plain",
      arboreal=True, bite="neuro"),
    S("צפע קרנף", 10, 40, 5, 90, 20, (70, 112, 150), (28, 38, 40), (186, 204, 84), 22, "viper",
      horns=True, zigzag=True),
    S("נחש גפן", 10, 35, 4, 120, 7, (134, 122, 98), (90, 80, 62), (200, 190, 160), 70, "racer", arboreal=True),
]
SPECIES_EUROPE = [      # temperate European forest
    S("נחש המים", 1, 0, 26, 95, 13, (104, 112, 72), (40, 44, 30), (236, 214, 90), 55, "viper", head="racer",
      collar=True, diet="frog"),
    S("זעמן חלקלק", 1, 0, 22, 65, 11, (150, 122, 92), (82, 62, 46), (200, 180, 150), 40, "viper", head="racer",
      bite="constrict"),
    S("נחש שוט ירוק", 1, 0, 20, 130, 12, (64, 84, 40), (40, 52, 26), (226, 206, 70), 85, "racer"),
    S("נחש אסקולפיוס", 2, 0, 14, 140, 13, (112, 96, 60), (80, 68, 42), (190, 170, 120), 60, "plain",
      arboreal=True, bite="constrict"),
    S("צפע מצוי", 2, 25, 14, 65, 15, (172, 160, 138), (40, 36, 32), (220, 210, 190), 32, "viper", zigzag=True),
    S("צפע אספ", 2, 28, 12, 65, 15, (178, 142, 100), (72, 52, 36), (226, 204, 170), 30, "viper"),
    S("נחש נמרי", 10, 0, 5, 80, 11, (200, 188, 164), (178, 52, 42), (240, 230, 210), 50, "viper", head="racer"),
    S("צפע קרני", 10, 35, 5, 75, 15, (172, 152, 132), (62, 52, 46), (220, 206, 186), 32, "viper",
      horns=True, zigzag=True),
]
SPECIES_AMERICA = [     # Sonoran / Mojave desert
    S("נחש מלך", 1, 0, 22, 100, 13, (30, 28, 28), (30, 28, 28), (236, 232, 218), 50, "bands",
      bands=[(30, 28, 28), (30, 28, 28), (236, 232, 218)], diet="snake", bite="constrict"),
    S("נחש גופר", 1, 0, 20, 110, 15, (210, 182, 124), (112, 72, 40), (236, 220, 180), 45, "viper", head="racer",
      bite="constrict"),
    S("נחש מבריק", 1, 0, 18, 90, 12, (228, 210, 172), (178, 142, 98), (246, 236, 214), 45, "viper", head="racer"),
    S("נחש לילה", 1, 3, 16, 50, 8, (192, 178, 152), (92, 76, 62), (226, 216, 196), 35, "viper", head="racer",
      bite="mild"),
    S("נחש אף-את", 2, 0, 12, 40, 8, (240, 222, 172), (30, 26, 26), (200, 76, 52), 50, "bands",
      bands=[(240, 222, 172), (30, 26, 26), (240, 222, 172), (200, 76, 52)]),
    S("בואה ורודה", 2, 0, 10, 70, 16, (204, 176, 164), (152, 100, 90), (232, 214, 204), 20, "racer",
      bite="constrict"),
    S("עכסן קרני", 2, 30, 14, 60, 13, (222, 198, 162), (172, 140, 110), (240, 226, 200), 40, "viper",
      horns=True, rattle=True),
    S("עכסן יהלומי", 2, 40, 12, 110, 19, (170, 150, 120), (88, 70, 56), (232, 222, 202), 32, "viper",
      zigzag=True, rattle=True),
    S("עכסן מוהבי", 10, 45, 5, 100, 17, (172, 172, 130), (90, 92, 64), (226, 226, 196), 32, "viper",
      zigzag=True, rattle=True, bite="neuro"),
    S("נחש אלמוגים", 10, 45, 5, 70, 11, (200, 40, 30), (25, 22, 22), (240, 210, 60), 45, "bands",
      bands=[(200, 40, 30), (240, 210, 60), (25, 22, 22), (25, 22, 22), (240, 210, 60)],
      head_color=(25, 22, 22), diet="snake", bite="neuro"),
    # The rarest snake in the world: the rattleless Santa Catalina rattlesnake.
    S("עכסן סנטה קטלינה", 100, 40, 1, 85, 16, (172, 164, 152), (112, 104, 98), (210, 204, 196), 32, "viper"),
]
SPECIES = SPECIES_ASIA
NEW_SPECIES_LOOK = dict(kind="bands", color=(40, 90, 170), pattern=(20, 30, 60), accent=(230, 190, 60),
                        bands=[(40, 90, 170), (230, 190, 60), (40, 90, 170), (20, 30, 60)], head="racer",
                        head_color=(20, 30, 60))

# ------------------------------------------------------------ snake guide book ---
# name -> (scientific name / Wikipedia page, max length, what it eats in the wild, one real fact).
# Photos are downloaded by tools/fetch_guide_images.py into assets/guide/ (Wikimedia Commons, with credits).
GUIDE = {
    "זעמן שחור": ("Dolichophis jugularis", "עד כ-2.5 מ'", "מכרסמים, לטאות וציפורים",
                  "מהנחשים הגדולים והמהירים בישראל. לא ארסי, אבל נושך בעוצמה כשתופסים אותו."),
    "חנק מצוי": ("Eryx jaculus", "עד 80 ס\"מ", "מכרסמים ולטאות",
                 "חי קבור בחול ותופס טרף מהמארב, ואז חונק אותו בליפופים."),
    "נחש חולות": ("Psammophis schokari", "עד 1.2 מ'", "לטאות, מכרסמים קטנים וציפורים",
                  "מהנחשים המהירים במדבר. שיני הארס שלו נמצאות בחלק האחורי של הפה."),
    "עכן קטן": ("Cerastes vipera", "עד 35 ס\"מ", "לטאות ומכרסמים קטנים",
                "קובר את עצמו בחול כך שרק העיניים בחוץ, וזז בתנועה צידית על החול."),
    "עכן גדול": ("Cerastes gasperettii", "עד 85 ס\"מ", "מכרסמים, לטאות וציפורים",
                 "צפע חולות של חצי האי ערב והנגב. פעיל בעיקר בלילה."),
    "צפע ארץ-ישראלי": ("Daboia palaestinae", "עד 1.3 מ'", "מכרסמים וציפורים",
                       "אחראי לרוב הכשות הנחשים בישראל - ויש נגדו נסיוב שמיוצר בארץ."),
    "עכן חרטומים": ("Cerastes cerastes", "עד 85 ס\"מ", "לטאות, מכרסמים וציפורים",
                    "על כל עין יש לו קשקש מחודד שנראה כמו קרן קטנה."),
    "פתן שחור": ("Walterinnesia aegyptia", "עד 1.3 מ'", "לטאות, ציפורים ומכרסמים",
                 "קרוב משפחה של הקוברות. ארס עצבי חזק, פעיל בעיקר בלילה."),
    "שרף עין גדי": ("Atractaspis engaddensis", "עד 80 ס\"מ", "לטאות ומכרסמים במחילות",
                    "מכיש הצידה בלי לפתוח את הפה - לכן אסור להחזיק אותו מאחורי הראש."),
    "פיתון מלכותי": ("Ball python", "עד 1.5 מ'", "מכרסמים וציפורים",
                     "כשהוא מפחד הוא מתגלגל לכדור ומחביא את הראש באמצע."),
    "נחש שיחים ירוק": ("Philothamnus irregularis", "עד 1 מ'", "צפרדעים ולטאות",
                       "לא מזיק - אבל אנשים מבלבלים אותו עם הממבה הירוקה."),
    "בומסלנג": ("Boomslang", "עד 1.8 מ'", "זיקיות, ציפורים וצפרדעים",
                "הארס שלו פועל לאט: תסמינים יכולים להופיע רק אחרי שעות."),
    "צפע שיחים": ("Atheris squamigera", "עד 75 ס\"מ", "צפרדעים, מכרסמים ולטאות",
                  "חי על שיחים ועצים ונאחז בענפים בעזרת הזנב."),
    "פתן גבוני": ("Gaboon viper", "עד 1.8 מ'", "מכרסמים וציפורים",
                  "יש לו את שיני הארס הארוכות ביותר מכל הנחשים - עד 5 ס\"מ."),
    "קוברת יער": ("Naja melanoleuca", "עד 2.7 מ'", "דגים, צפרדעים, מכרסמים ונחשים",
                  "מהקוברות הגדולות באפריקה, ושחיינית מצוינת."),
    "ממבה ירוקה": ("Western green mamba", "עד 2 מ'", "ציפורים ומכרסמים",
                   "חיה כמעט כל הזמן על עצים. ארס עצבי מהיר."),
    "צפע קרנף": ("Bitis nasicornis", "עד 1.2 מ'", "מכרסמים, צפרדעים ודגים",
                 "קרניים על האף וצבעים עזים שדווקא מסווים אותו על רצפת היער."),
    "נחש גפן": ("Thelotornis kirtlandii", "עד 1.4 מ'", "לטאות, צפרדעים וציפורים",
                "לאישונים שלו צורה של חור מנעול אופקי, והוא נראה בדיוק כמו ענף."),
    "נחש המים": ("Grass snake", "עד 1.5 מ'", "צפרדעים, קרפדות ודגים",
                 "כשמאיימים עליו הוא מעמיד פני מת - הופך על הגב ופותח את הפה."),
    "זעמן חלקלק": ("Smooth snake", "עד 70 ס\"מ", "לטאות ומכרסמים קטנים",
                   "חונק את הטרף שלו בליפופים, למרות שהוא נחש קטן."),
    "נחש שוט ירוק": ("Hierophis viridiflavus", "עד 1.5 מ'", "לטאות, מכרסמים וציפורים",
                     "מהיר מאוד ונושך כשתופסים אותו, אבל לא מסוכן לאדם."),
    "נחש אסקולפיוס": ("Aesculapian snake", "עד 2 מ'", "מכרסמים וציפורים",
                      "מטפס מצוין על עצים. הנחש שעל מטה אסקלפיוס - סמל הרפואה."),
    "צפע מצוי": ("Vipera berus", "עד 65 ס\"מ", "מכרסמים, לטאות וצפרדעים",
                 "הנחש שחי הכי צפונה בעולם - אפילו מעבר לחוג הקוטב."),
    "צפע אספ": ("Vipera aspis", "עד 75 ס\"מ", "מכרסמים ולטאות",
                "קצה האף שלו מעט מורם כלפי מעלה."),
    "נחש נמרי": ("Zamenis situla", "עד 1 מ'", "מכרסמים",
                 "נחשב לאחד הנחשים היפים באירופה, עם כתמים אדומים כמו של נמר."),
    "צפע קרני": ("Vipera ammodytes", "עד 95 ס\"מ", "מכרסמים, לטאות וציפורים",
                 "קרן רכה על קצה האף. נחשב לאחד הנחשים המסוכנים באירופה."),
    "נחש מלך": ("California kingsnake", "עד 1.2 מ'", "נחשים אחרים, מכרסמים ולטאות",
                "אוכל נחשים - גם עכסנים - ומחוסן במידה רבה לארס שלהם."),
    "נחש גופר": ("Pituophis catenifer", "עד 2 מ'", "מכרסמים, ציפורים וביצים",
                 "מחקה עכסן: לוחש בקול ומנער את הזנב כדי להפחיד."),
    "נחש מבריק": ("Arizona elegans", "עד 1 מ'", "לטאות ומכרסמים",
                  "הקשקשים החלקים שלו נותנים לו ברק מיוחד. פעיל בלילה."),
    "נחש לילה": ("Hypsiglena", "עד 50 ס\"מ", "לטאות, צפרדעים וביצים של זוחלים",
                 "קטן ופעיל בלילה. ארס חלש מאוד שלא מסוכן לאדם."),
    "נחש אף-את": ("Chionactis occipitalis", "עד 40 ס\"מ", "חרקים, עקרבים ועכבישים",
                  "שוחה בתוך החול בעזרת האף השטוח שלו, כמו את חפירה."),
    "בואה ורודה": ("Rosy boa", "עד 1.1 מ'", "מכרסמים וציפורים קטנות",
                   "מהבואות היחידות בארצות הברית. איטי ורגוע מאוד."),
    "עכסן קרני": ("Crotalus cerastes", "עד 80 ס\"מ", "לטאות ומכרסמים",
                  "זז בתנועה צידית על החול ומשאיר סימנים בצורת J."),
    "עכסן יהלומי": ("Western diamondback rattlesnake", "עד 1.8 מ'", "מכרסמים וציפורים",
                    "הרעשן בזנב מקבל טבעת חדשה בכל פעם שהנחש משיל את עורו."),
    "עכסן מוהבי": ("Crotalus scutulatus", "עד 1.3 מ'", "מכרסמים ולטאות",
                   "בארס שלו יש רעלן עצבי - מהעכסנים המסוכנים ביותר."),
    "נחש אלמוגים": ("Micruroides euryxanthus", "עד 55 ס\"מ", "נחשים עיוורים ונחשים קטנים",
                    "ארס עצבי חזק, אבל הוא ביישן ונושך רק לעיתים נדירות."),
    "עכסן סנטה קטלינה": ("Crotalus catalinensis", "עד 75 ס\"מ", "מכרסמים וציפורים",
                         "חי רק באי אחד במפרץ קליפורניה ואיבד את הרעשן - בסכנת הכחדה חמורה."),
}
BITE_INFO = {
    "harmless": "לא ארסי. הנשיכה כואבת אבל לא מסוכנת - שוטפים ומחטאים את הפצע.",
    "constrict": "לא ארסי. חונק את הטרף בליפופים. אם נכרך על היד - פורמים אותו בעדינות מהזנב.",
    "mild": "ארס חלש מהשיניים האחוריות. גורם לנפיחות מקומית שחולפת לבד.",
    "hemo": "ארס דם ורקמות: כאב חזק, נפיחות ודימום. צריך נסיוב - ומהר לבית חולים.",
    "neuro": "ארס עצבי: פוגע בשרירים ובנשימה. מצב חירום - נסיוב מיד!",
}
FEEDING = {
    "rodent": "בטרריום: עכבר או גרביל קטן פעם בשבוע-שבועיים, תמיד עם פינצטה ארוכה.",
    "frog": "בטרריום: צפרדעים או דגים קטנים פעמיים בשבוע, ליד כלי מים גדול.",
    "snake": "בטרריום: אוכל נחשים אחרים! מגדלים אותו לבד בטרריום, בלי שותפים.",
}


# -------------------------------------------------------------------- story mode ---
# The adventure of a beginner snake explorer, guided by a mentor. Each chapter is one stage;
# its missions teach the game one skill at a time. Dialogue lines are (speaker, text).
SPEAKERS = {
    "mentor": dict(name="פרופסור אלונה", look=dict(shirt=(150, 64, 74), hat=None, pack=None, coat=(226, 218, 196),
                                                  hair=(176, 172, 170), bun=True, glasses=True)),
    "friend": dict(name="החבר", look=dict(shirt=(70, 110, 150), hat=(196, 58, 48), pack=(96, 64, 40), cap=True)),
    "you": dict(name="אתם", look=dict()),
}
RANKS = ["חוקרים מתחילים", "חוקרי שטח", "מומחי זוחלים", "זואולוגים בכירים", "הזואולוגים המצליחים בעולם"]
STORY_ASSIST = dict(strike=1.6, damage=0.75)     # story mode is gentler: more time to pin, softer bites
SAFE_BITES = ("harmless", "constrict", "mild")
NAME_MAX = 16                                    # longest player name the name screen accepts


def Q(qid, text, event, test=None, optional=False, line=None):
    """A mission: done when game event `event` happens and test(game, event_args) is true."""
    return dict(id=qid, text=text, event=event, test=test or (lambda g, kw: True), optional=optional, line=line)


def _snake(kw):
    return kw.get("snake") or {}


STORY = [
    dict(title="הלילה הראשון במדבר",
         home_intro=[("mentor", "שלום {name}! אני פרופסור אלונה, חוקרת זוחלים. שמעתי שאתם רוצים להיות זואולוגים?"),
                     ("you", "כן! נחשים זה הדבר הכי מעניין בעולם!"),
                     ("mentor", "מצוין. כדי לקבל את התואר 'זואולוג מצליח' תצאו לארבע משלחות: אסיה, אפריקה, "
                                "אירופה ואמריקה."),
                     ("mentor", "קודם כל - ציוד. נעלי טיולים גבוהות, שק לנחשים ומקל נחשים. בלעדיהם לא יוצאים "
                                "לשטח!"),
                     ("mentor", "קחו גם את ספר זיהוי הנחשים, ואם אפשר - נסיוב וערכת עזרה ראשונה. "
                                "אני אהיה איתכם בקשר בטלפון.")],
         home=[Q("c1_gear", "לאסוף נעליים, שק ומקל נחשים", "pickup",
                 lambda g, kw: {"boots", "bag", "hook"} <= g.player.inventory,
                 line=("mentor", "מצוין! עם המקל מצמידים את ראש הנחש לקרקע - כך הוא לא יכול להכיש.")),
               Q("c1_book", "לקחת את ספר זיהוי הנחשים", "pickup", lambda g, kw: kw.get("item") == "book",
                 line=("mentor", "בספר יש תמונה ומידע על כל נחש. בשטח לוחצים B כדי לפתוח אותו.")),
               Q("c1_aid", "בונוס: לקחת נסיוב וערכת עזרה ראשונה", "pickup",
                 lambda g, kw: {"medkit", "antivenom"} <= g.player.inventory, optional=True,
                 line=("mentor", "חכם מאוד. V לנסיוב אחרי הכשה ארסית, F לחבישה.")),
               Q("c1_go", "לצאת לאוטו (הדלת למטה)", "leave")],
         arrive=[("mentor", "הגעתם למדבר! נחשי מדבר יוצאים בלילה, כשקריר. חכו ליד האוטו עד שיחשיך."),
                 ("mentor", "בינתיים הסתכלו מסביב: סלעים, שיחים ועקבות בחול - שם הנחשים מתחבאים ביום.")],
         night=[("mentor", "הלילה ירד! הפנס פונה לאן שאתם מסתכלים - העכבר מכוון אותו."),
                ("mentor", "רוב הנחשים כאן לא ארסיים. התחילו עם נחש לא ארסי - ותמיד בדקו בספר מי עומד "
                           "מולכם.")],
         field=[Q("c1_night", "לחכות ללילה", "night"),
                Q("c1_safe", "לתפוס נחש לא ארסי", "bag", lambda g, kw: _snake(kw).get("bite") in SAFE_BITES,
                  line=("mentor", "יפה מאוד {name} - הנחש הראשון שלכם! עכשיו נחש ארסי: כשהוא מנסה להכיש - רווח "
                                  "מהר!")),
                Q("c1_pin", "להצמיד ראש של נחש ארסי (רווח)", "pin",
                  lambda g, kw: _snake(kw).get("bite") in ("hemo", "neuro"),
                  line=("mentor", "בדיוק ככה! הצמדה עם המקל היא הדבר הכי חשוב שזואולוג לומד.")),
                Q("c1_read", "לפתוח את הספר בשטח (B)", "guide", lambda g, kw: g.guide_prev == "field",
                  line=("mentor", "תמיד בודקים בספר: כמה הנחש מסוכן ומה הוא אוכל.")),
                Q("c1_rodent", "לתפוס מכרסם - אוכל לנחש בבית", "bag",
                  lambda g, kw: kw.get("critter") is not None,
                  line=("mentor", "מכרסם בשק! בבית תוכלו להאכיל בו נחש בטרריום.")),
                Q("c1_points", "לצבור 100 נקודות", "points", lambda g, kw: g.stage_earned >= TARGET_POINTS),
                Q("c1_star", "בונוס: לתפוס נחש של 10 נקודות", "bag",
                  lambda g, kw: _snake(kw).get("points", 0) >= 10, optional=True,
                  line=("mentor", "נחש נדיר! זה בדיוק מה שזואולוגים מחפשים."))],
         boss_open=[("mentor", "עבודה מצוינת! קיבלתי דיווח על מערה בקצה המדבר... משהו גדול מתחבא שם."),
                    ("mentor", "זו אמא הנחשה הגדולה. רווח = מכה עם המקל. כשהיא רועדת - זוזו, היא עומדת "
                               "לקפוץ!")],
         end=[("mentor", "{name}, ניצחתם את אמא הנחשה הגדולה! המשלחת הראשונה הושלמה."),
              ("mentor", "מהיום אתם 'חוקרי שטח'. נתראה בבית - הבא בתור: יער הגשם באפריקה!")]),
    dict(title="נחשים מעל הראש",
         home_intro=[("mentor", "ברוכים השבים, {name}! אם תפסתם נחש - שימו אותו בטרריום ליד החלון ונסו להאכיל אותו."),
                     ("mentor", "המשלחת הבאה: יער הגשם באפריקה. שם הנחשים חיים גם למעלה, על העצים.")],
         home=[Q("c2_pet", "בונוס: להאכיל נחש בטרריום", "pet_fed", optional=True,
                 line=("mentor", "הנחש שלכם שבע ומרוצה. זואולוג טוב יודע מה כל נחש אוכל.")),
               Q("c2_go", "לצאת לאוטו", "leave")],
         arrive=[("mentor", "יער הגשם! הסתכלו למעלה: זנב שמשתלשל מבין העלים אומר שנחש מחכה שם."),
                 ("mentor", "אם נחש קופץ עליכם מעץ - אל תיבהלו. רווח, והוא מוצמד.")],
         night=[("mentor", "לילה ביער. שומעים את הצפרדעים? איפה שיש צפרדעים - יש גם מי שאוכל אותן.")],
         field=[Q("c2_night", "לחכות ללילה", "night"),
                Q("c2_drop", "לשרוד נחש שקופץ מעץ (רווח)", "pin",
                  lambda g, kw: getattr(kw.get("obj"), "ambushed", False),
                  line=("mentor", "תגובה מהירה! ככה שורדים ביער.")),
                Q("c2_frog", "לתפוס צפרדע", "bag", lambda g, kw: (kw.get("critter") or {}).get("frog", False),
                  line=("mentor", "צפרדע! יש נחשים שאוכלים בעיקר צפרדעים - בדקו בספר.")),
                Q("c2_tree", "לתפוס נחש עצים", "bag", lambda g, kw: _snake(kw).get("arboreal", False),
                  line=("mentor", "נחש עצים בשק - כל הכבוד!")),
                Q("c2_points", "לצבור 100 נקודות", "points", lambda g, kw: g.stage_earned >= TARGET_POINTS),
                Q("c2_star", "בונוס: לתפוס ממבה ירוקה", "bag", lambda g, kw: _snake(kw).get("name") == "ממבה ירוקה",
                  optional=True, line=("mentor", "ממבה ירוקה! אחד הנחשים המרשימים באפריקה."))],
         end=[("mentor", "מדהים, {name}! עברתם את יער הגשם."),
              ("mentor", "דרגה חדשה: מומחי זוחלים. הבא בתור - יער באירופה... ושם יש ציידים.")]),
    dict(title="ציידים ביער",
         home_intro=[("mentor", "{name}, באירופה יש ציידים שמניחים מלכודות ברזל. הסתכלו על הרצפה כל הזמן."),
                     ("mentor", "ואם תמצאו חיה במלכודת - שחררו אותה מהר (T), לפני שהציידים מגיעים.")],
         home=[Q("c3_pet", "בונוס: להאכיל נחש בטרריום", "pet_fed", optional=True), Q("c3_go", "לצאת לאוטו", "leave")],
         arrive=[("mentor", "הגעתם. חבר שלי מחכה לכם ליד המדורה ביער - הוא יעזור לכם.")],
         night=[("mentor", "בלילה קשה לראות מלכודות. לכו לאט, ושימו את הפנס על הרצפה.")],
         field=[Q("c3_friend", "לפגוש את החבר ליד המדורה", "friend",
                  line=("friend", "היי! גם אני רוצה להיות זואולוג. יש לי פנס חזק - אני אראה לכם איפה הנחשים.")),
                Q("c3_night", "לחכות ללילה", "night"),
                Q("c3_trap", "לשחרר חיה ממלכודת (T)", "trap_free",
                  line=("mentor", "הצלתם אותה! זואולוגים שומרים על כל בעלי החיים - לא רק על נחשים.")),
                Q("c3_three", "לתפוס 3 מינים שונים של נחשים", "bag",
                  lambda g, kw: len(g.story.species.get(g.stage_i, ())) >= 3,
                  line=("friend", "שלושה מינים! הספר שלנו מתמלא.")),
                Q("c3_points", "לצבור 100 נקודות", "points", lambda g, kw: g.stage_earned >= TARGET_POINTS),
                Q("c3_star", "בונוס: לתפוס נחש נמרי", "bag", lambda g, kw: _snake(kw).get("name") == "נחש נמרי",
                  optional=True, line=("mentor", "נחש נמרי - אחד הנחשים היפים באירופה!"))],
         end=[("friend", "היה כיף! אני בא איתכם לאמריקה."),
              ("mentor", "דרגה חדשה, {name}: זואולוגים בכירים. נשארה משלחת אחת - והכי קשה.")]),
    dict(title="הנחש הנדיר בעולם",
         home_intro=[("mentor", "{name}, המשלחת האחרונה: המדבר באמריקה - ארץ העכסנים."),
                     ("mentor", "אומרים שבאי אחד ליד מקסיקו חי הנחש הנדיר בעולם... ואולי יש כאלה גם כאן.")],
         home=[Q("c4_pet", "בונוס: להאכיל נחש בטרריום", "pet_fed", optional=True), Q("c4_go", "לצאת לאוטו", "leave")],
         arrive=[("friend", "תקשיבו... שומעים רעשן? זה עכסן - הוא מזהיר אותנו להתרחק."),
                 ("mentor", "נחשי מלך אוכלים עכסנים, ובואות חונקות. כל נחש כאן שונה - השתמשו בספר!")],
         night=[("friend", "הלילה! בואו נחפש.")],
         field=[Q("c4_night", "לחכות ללילה", "night"),
                Q("c4_rattle", "לתפוס עכסן", "bag", lambda g, kw: "עכסן" in _snake(kw).get("name", ""),
                  line=("friend", "עכסן בשק! שמעתם איך הרעשן שלו עבד?")),
                Q("c4_coil", "להשתחרר מנחש חונק (רווח)", "constrict_free",
                  line=("mentor", "השתחררתם! נחשים חונקים לא ארסיים, אבל הם חזקים מאוד.")),
                Q("c4_points", "לצבור 100 נקודות", "points", lambda g, kw: g.stage_earned >= TARGET_POINTS),
                Q("c4_star", "בונוס: למצוא את עכסן סנטה קטלינה", "bag",
                  lambda g, kw: _snake(kw).get("name") == "עכסן סנטה קטלינה", optional=True,
                  line=("mentor", "לא ייאמן, {name}! הנחש הנדיר בעולם!"))],
         boss_open=[("mentor", "שמעתם את זה? משהו גדול רועש בקניון..."),
                    ("friend", "זה השור הגדול! כשהוא מגרד ברגל - הוא עומד להסתער. זוזו הצידה, ותכו כשהוא "
                               "מסוחרר.")],
         end=[("friend", "הצלחנו! ותראו את הנחש הזה... אני לא מכיר אותו!"),
              ("mentor", "גם אני לא! גיליתם זן חדש של נחש!"),
              ("mentor", "{name}, מגיע לכם התואר: הזואולוגים המצליחים בעולם. אני כל כך גאה בכם!")]),
]
STORY_TRIGGERS = {          # one-time tips from the mentor the first time something happens
    "bite_harmless": [("mentor", "נשיכה של נחש לא ארסי - כואב, אבל לא מסוכן. שוטפים את הפצע וממשיכים.")],
    "bite_constrict": [("mentor", "זה נחש חונק - הוא לא ארסי! לחצו רווח שוב ושוב כדי לפרום את הליפופים.")],
    "bite_mild": [("mentor", "ארס חלש - היד תתנפח קצת ותעבור. לא צריך נסיוב.")],
    "bite_hemo": [("mentor", "הוכשתם מנחש ארסי! V לנסיוב אם לקחתם אותו. בטבע - מיד לבית חולים!")],
    "bite_neuro": [("mentor", "ארס עצבי - זה הכי מסוכן! נסיוב עכשיו (V), ואם אין - חבישה (F)!")],
    "trap_step": [("mentor", "מלכודת! ביער מסתכלים על הרצפה כשהולכים.")],
    "hunters": [("mentor", "ציידים מתקרבים! שחררו את החיה מהר - T!")],
    "bonus": [("mentor", "תצפית נדירה מאוד - שווה 200 נקודות!")],
}


class Story:
    """Story progress: finished missions, one-time tips already shown, species caught per chapter."""

    def __init__(self):
        self.done = set()
        self.seen = set()
        self.species = {}


def wrap_text(text, size, width):
    """Split a Hebrew sentence into lines that fit `width` pixels (word order kept logical)."""
    words, lines, cur = tr(text).split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if font(size).size(heb(trial))[0] > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


# Small animals: snake food for pets, and points (doc: gerbils and jerboas; frogs / kangaroo rats elsewhere).
CRITTERS = {
    "gerbil": dict(name="גרביל", points=1, food="rodent", color=(196, 160, 112), tail=14, speed=150, hop=False),
    "jerboa": dict(name="ירבוע", points=2, food="rodent", color=(214, 180, 126), tail=26, speed=210, hop=True,
                   big_ears=True),
    "kangaroo_rat": dict(name="חולדת קנגורו", points=2, food="rodent", color=(186, 148, 104), tail=24, speed=200,
                         hop=True),
    "frog": dict(name="צפרדע", points=1, food="frog", color=(96, 130, 62), tail=0, speed=130, hop=True, frog=True),
}
TRAP_ANIMALS = {
    "fox": dict(name="שועל", points=5, color=(196, 100, 44), size=(17, 8), tail=(214, 120, 60)),
    "hare": dict(name="ארנבת", points=5, color=(150, 126, 100), size=(13, 8), tail=(230, 224, 214)),
    "badger": dict(name="גירית", points=5, color=(120, 118, 114), size=(15, 10), tail=(90, 88, 86)),
}

STAGES = [
    dict(title="אסיה - מדבר", place="למדבר באסיה", biome="desert", species=SPECIES_ASIA,
         critters=["gerbil", "jerboa"], boss="mother", seed=7, sand=SAND,
         rock=((128, 112, 96), (162, 146, 124)), traps=False, friend=None),
    dict(title="אפריקה - יער", place="ליער באפריקה", biome="forest", forest="tropical", species=SPECIES_AFRICA,
         critters=["frog"], boss=None, seed=17, traps=False, friend=None),
    dict(title="אירופה - יער", place="ליער באירופה", biome="forest", forest="temperate", species=SPECIES_EUROPE,
         critters=["frog"], boss=None, seed=27, traps=True, friend="meet"),
    dict(title="אמריקה - מדבר", place="למדבר באמריקה", biome="desert", species=SPECIES_AMERICA,
         critters=["kangaroo_rat"], boss="bull", seed=37, sand=(218, 166, 118),
         rock=((150, 98, 76), (186, 128, 98)), cacti=True, traps=False, friend="with"),
]
# Travel: home (Israel) -> airport -> flight to the continent -> drive to the site. map_pos = (lon, lat).
HOME_GEO = (35.0, 31.5)
GUIDE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "guide")
ICON_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icon.png")
FONT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "fonts", "LiberationSans-Bold.ttf")
if not getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(os.path.abspath(__file__))
elif sys.platform == "darwin":
    # macOS may run a downloaded app from a read-only location, so settings can't live beside it.
    APP_DIR = os.path.expanduser("~/Library/Application Support/Snakes")
    os.makedirs(APP_DIR, exist_ok=True)
else:
    # A one-file exe unpacks to a temp folder that is wiped on exit, so settings must live beside the exe.
    APP_DIR = os.path.dirname(sys.executable)
SETTINGS_PATH = os.path.join(APP_DIR, "settings.json")   # sound settings
# the sound menu (Esc): sliders, an on/off switch, and two actions
SOUND_MENU = [("master", "עוצמה כללית"), ("music", "מוזיקה"), ("sfx", "אפקטים"),
              ("ambient", "צלילי רקע (טבע ונסיעה)"), ("voices", "קולות בשיחות"), ("lang", "שפה / Language"),
              ("resume", "חזרה למשחק"), ("quit", "יציאה מהמשחק")]
VOLUME_STEP = 0.05
TITLE_BUTTONS = [("מצב סיפור", "הרפתקה לחוקר המתחיל - מומלץ!"), ("משחק חופשי", "כל השלבים, בלי הדרכה"),
                 ("יציאה", "סגירת המשחק")]
MOUSE_HOLD = 2.0               # seconds after the last mouse move during which the player faces the cursor
for _st, _extra in zip(STAGES, (
        dict(continent="אסיה", map_pos=(63, 42), drive_tint=None),
        dict(continent="אפריקה", map_pos=(20, 0), drive_tint=(118, 196, 112)),
        dict(continent="אירופה", map_pos=(16, 50), drive_tint=(140, 186, 128)),
        dict(continent="אמריקה", map_pos=(-114, 33), drive_tint=(255, 188, 160)))):
    _st.update(_extra)
BOSS_LOOK = dict(kind="viper", color=(112, 106, 64), pattern=(52, 48, 30), accent=(178, 168, 112),
                 horns=True, zigzag=False)
BABY_LOOK = dict(kind="viper", color=(186, 182, 116), pattern=(104, 102, 58), accent=(226, 220, 168),
                 horns=False, zigzag=True)

DARK = (25, 20, 30)
WHITE = (245, 245, 240)
RED = (220, 60, 50)
GREEN = (80, 190, 90)
GOLD = (245, 200, 70)
SKIN = (226, 184, 148)
NIGHT_COLOR = (6, 10, 30)

LIGHT_DIR = V(-0.55, -0.83)    # key light from the top-left, used for highlights
SHADOW_DIR = V(0.62, 0.78)     # shadows fall to the bottom-right
SHADOW_ALPHA = 85

# Type scale - only these sizes are used.
T_HINT, T_LABEL, T_MSG, T_TITLE = 14, 17, 22, 44

# ------------------------------------------------------------- hebrew text ---
# pygame has no bidi support, so Hebrew renders backwards unless we flip it.
# Prefer python-bidi when installed; the fallback handles simple mixed lines.
try:
    from bidi.algorithm import get_display as _bidi
except ImportError:
    _bidi = None

_MIRROR = str.maketrans("()[]{}<>", ")(][}{><")
_LTR_RUN = re.compile(r"[A-Za-z0-9%][A-Za-z0-9 .,:%/+\-]*[A-Za-z0-9%]|[A-Za-z0-9%]")


def heb(text):
    text = tr(text)                      # English mode: Hebrew text is swapped for its translation (lang.py)
    if not re.search(r"[֐-׿]", text):
        return text
    if _bidi:
        return _bidi(text)
    flipped = text[::-1].translate(_MIRROR)
    return _LTR_RUN.sub(lambda m: m.group(0)[::-1], flipped)


_fonts = {}


def font(size):
    if size not in _fonts:
        # Bundled, because some PCs resolve a system font that has no Hebrew letters.
        _fonts[size] = pygame.font.Font(FONT_PATH, size)
    return _fonts[size]


@lru_cache(maxsize=1024)
def _text(text, size, color):
    return font(size).render(heb(text), True, color)


@lru_cache(maxsize=1024)
def _text_shadow(text, size):
    img = font(size).render(heb(text), True, (0, 0, 0))
    img.set_alpha(150)
    return img


def draw_text(surf, text, size, color, pos, align="topleft", shadow=True):
    img = _text(text, size, tuple(color))
    rect = img.get_rect(**{align: (int(pos[0]), int(pos[1]))})
    if shadow:
        surf.blit(_text_shadow(text, size), rect.move(1, 2))
    surf.blit(img, rect)
    return rect


# ------------------------------------------------------------ math / color ---
def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    return tuple(int(lerp(a, b, t)) for a, b in zip(c1, c2))


def shade(c, f):
    return tuple(clamp(int(v * f), 0, 255) for v in c[:3])


def smoothstep(e0, e1, x):
    t = clamp((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def ipts(pts):
    return [(int(round(p[0])), int(round(p[1]))) for p in pts]


# ------------------------------------------------------- drawing primitives ---
def aa_poly(surf, color, pts, aa=True):
    if len(pts) < 3:
        return
    p = ipts(pts)
    gfx.filled_polygon(surf, p, color)
    if aa and len(color) == 3:
        gfx.aapolygon(surf, p, color)


def aa_circle(surf, color, c, r):
    r = int(round(r))
    if r < 1:
        return
    x, y = int(round(c[0])), int(round(c[1]))
    gfx.filled_circle(surf, x, y, r, color)
    if len(color) == 3:
        gfx.aacircle(surf, x, y, r, color)


def oriented_ellipse(c, f, a, b, n=16):
    """Ellipse points with semi-axis a along direction f and b across it."""
    c, f = V(c), V(f)
    r = V(-f.y, f.x)
    return [c + f * (math.cos(k * math.tau / n) * a) + r * (math.sin(k * math.tau / n) * b) for k in range(n)]


def capsule(surf, color, a, b, w):
    """Thick anti-aliased line with round caps."""
    a, b = V(a), V(b)
    d = b - a
    if d.length_squared() > 1e-6:
        n = V(-d.y, d.x).normalize() * (w / 2)
        aa_poly(surf, color, [a + n, b + n, b - n, a - n])
    aa_circle(surf, color, a, w / 2)
    aa_circle(surf, color, b, w / 2)


def opaque_surface(size):
    """Solid (no alpha) surface. A bare pygame.Surface(size) copies the display's format, and on macOS that
    includes an alpha channel - shadows and anti-aliased shapes drawn onto it then punch see-through boxes."""
    return pygame.Surface(size, 0, 32)


@lru_cache(maxsize=128)
def soft_blob(w, h, alpha=110, color=(0, 0, 0)):
    """Blurred ellipse (blur = draw small, smooth-scale up). Used for soft shadows and glows."""
    pad = int(max(w, h) * 0.3) + 6
    size = (w + pad * 2, h + pad * 2)
    big = pygame.Surface(size, pygame.SRCALPHA)
    # Transparent pixels must carry the blob's own colour: smoothscale blends RGB too, so the default
    # transparent BLACK would bleed into a white/warm blob and leave a dark rim (clouds, steam, lamp glows).
    big.fill((*color, 0))
    pygame.draw.ellipse(big, (*color, alpha), (pad, pad, w, h))
    # Shrink, then grow back in 2x steps: repeated bilinear passes give a smooth blur without stair steps.
    # q keeps a few transparent pixels of padding in the small image so the blur never hits the edge.
    q = int(clamp(pad // 3, 2, 8))
    img = pygame.transform.smoothscale(big, (max(2, size[0] // q), max(2, size[1] // q)))
    while img.get_width() * 2 < size[0] and img.get_height() * 2 < size[1]:
        img = pygame.transform.smoothscale(img, (img.get_width() * 2, img.get_height() * 2))
    return pygame.transform.smoothscale(img, size)


def blit_center(dst, src, c, flags=0):
    dst.blit(src, src.get_rect(center=(int(c[0]), int(c[1]))), special_flags=flags)


@lru_cache(maxsize=64)
def radial_gradient(radius, color=(0, 0, 0), a_center=255, a_edge=0, power=1.6):
    n = max(8, radius // 2)
    small = pygame.Surface((n, n), pygame.SRCALPHA)
    c = n / 2
    for y in range(n):
        for x in range(n):
            d = math.hypot(x + 0.5 - c, y + 0.5 - c) / c
            a = a_edge + (a_center - a_edge) * (1 - d) ** power if d < 1 else a_edge
            small.set_at((x, y), (*color, int(a)))
    return pygame.transform.smoothscale(small, (radius * 2, radius * 2))


@lru_cache(maxsize=64)
def _panel_surf(w, h, alpha, radius):
    p = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(p, (14, 12, 16, alpha), p.get_rect(), border_radius=radius)
    pygame.draw.rect(p, (255, 255, 255, 34), p.get_rect(), 1, border_radius=radius)
    top = p.get_rect().inflate(-2, -h // 2)
    top.top = 1
    gloss = pygame.Surface(top.size, pygame.SRCALPHA)     # blended on top (drawing it directly would REPLACE
    pygame.draw.rect(gloss, (255, 255, 255, 10), gloss.get_rect(), border_radius=radius)   # the panel's alpha)
    p.blit(gloss, top.topleft)
    return p


def panel(surf, rect, alpha=150, radius=10):
    r = pygame.Rect(rect)
    surf.blit(_panel_surf(r.w, r.h, alpha, radius), r)


@lru_cache(maxsize=1024)
def text_outlined(text, size, color):
    """Text with a dark 2px outline - stays readable on any background (wood, rugs, glows, night)."""
    img = _text(text, size, color)
    edge = font(size).render(heb(text), True, (8, 6, 10))
    out = pygame.Surface((img.get_width() + 4, img.get_height() + 4), pygame.SRCALPHA)
    for dx in (-2, -1, 0, 1, 2):
        for dy in (-2, -1, 0, 1, 2):
            if abs(dx) + abs(dy) in (1, 2, 3):
                out.blit(edge, (2 + dx, 2 + dy))
    out.blit(img, (2, 2))
    return out


def fit_outlined(text, size, color, max_w, min_size=11):
    """Outlined text that fits max_w pixels: a slightly smaller font first, then trimmed with '…'."""
    img = text_outlined(text, size, color)
    while img.get_width() > max_w and size > min_size:
        size -= 1
        img = text_outlined(text, size, color)
    if img.get_width() > max_w:
        words = tr(text).split()
        while len(words) > 1 and img.get_width() > max_w:
            words.pop()
            img = text_outlined(" ".join(words) + "…", size, color)
    return img


def tag(surf, text, size, color, center, alpha=150):
    """Label on a near-opaque dark backing with outlined text, so it never melts into the scene behind it."""
    img = text_outlined(text, size, tuple(color))
    r = img.get_rect(center=(int(center[0]), int(center[1])))
    panel(surf, r.inflate(14, 4), max(alpha, 215), radius=8)
    surf.blit(img, r)


def bar(surf, rect, frac, color, back=(34, 22, 22), rtl=False):
    """Rounded gauge. rtl=True fills from the right edge, matching Hebrew reading direction."""
    r = pygame.Rect(rect)
    rad = r.h // 2
    pygame.draw.rect(surf, back, r, border_radius=rad)
    frac = clamp(frac, 0, 1)
    if frac > 0:
        fr = r.copy()
        fr.w = max(r.h, int(r.w * frac))
        if rtl:
            fr.right = r.right
        pygame.draw.rect(surf, shade(color, 0.8), fr, border_radius=rad)
        top = fr.inflate(-2, 0)
        top.h = max(2, int(r.h * 0.6))
        top.top = fr.top + 1
        pygame.draw.rect(surf, color, top, border_radius=top.h // 2)
        gloss = fr.inflate(-max(6, r.h), 0)
        gloss.h = max(1, r.h // 4)
        gloss.top = fr.top + 2
        pygame.draw.rect(surf, mix(color, (255, 255, 255), 0.45), gloss, border_radius=gloss.h)
    pygame.draw.rect(surf, (0, 0, 0), r, 1, border_radius=rad)


# ---------------------------------------------------------------- textures ---
def noise_layer(w, h, cell, rng):
    cw, ch = int(w / cell) + 3, int(h / cell) + 3
    small = opaque_surface((cw, ch))
    for y in range(ch):
        for x in range(cw):
            v = rng.randint(0, 255)
            small.set_at((x, y), (v, v, v))
    return pygame.transform.smoothscale(small, (int(cw * cell), int(ch * cell)))


def fbm(w, h, rng, cells):
    """Grey multi-octave value noise: big soft shapes plus finer detail."""
    out = opaque_surface((w, h))
    for i, cell in enumerate(cells):
        layer = noise_layer(w, h, cell, rng)
        layer.set_alpha(255 if i == 0 else int(255 / (i + 1.4)))
        out.blit(layer, (-int(cell), -int(cell)))
    return out


def tint_noise(surf, rng, cells, tint, rect=None):
    """Add tinted noise on top of a surface (tint = max added color)."""
    w, h = surf.get_size() if rect is None else rect.size
    n = fbm(w, h, rng, cells)
    n.fill(tint, special_flags=pygame.BLEND_RGB_MULT)
    surf.blit(n, (0, 0) if rect is None else rect.topleft, special_flags=pygame.BLEND_RGB_ADD)


def add_grain(surf, rng, amt=14):
    w, h = surf.get_size()
    for flag in (pygame.BLEND_RGB_ADD, pygame.BLEND_RGB_SUB):
        tile = opaque_surface((128, 128))
        for y in range(128):
            for x in range(128):
                v = rng.randint(0, amt)
                tile.set_at((x, y), (v, v, v))
        for x in range(0, w, 128):
            for y in range(0, h, 128):
                surf.blit(tile, (x, y), special_flags=flag)


def push_out(pos, radius, circles=(), rects=()):
    """Move pos (in place) out of circular and rectangular obstacles."""
    for c, r in circles:
        d = pos - c
        m = r + radius
        if d.length_squared() < m * m:
            if d.length_squared() < 1e-6:
                d = V(0, 1)
            pos.update(c + d.normalize() * m)
    for rect in rects:
        near = V(clamp(pos.x, rect.left, rect.right), clamp(pos.y, rect.top, rect.bottom))
        d = pos - near
        if d.length_squared() >= radius * radius:
            continue
        if d.length_squared() > 1e-6:
            pos.update(near + d.normalize() * radius)
        else:   # centre is inside the rect: leave through the closest side
            gaps = {"l": pos.x - rect.left, "r": rect.right - pos.x, "t": pos.y - rect.top, "b": rect.bottom - pos.y}
            side = min(gaps, key=gaps.get)
            if side == "l":
                pos.x = rect.left - radius
            elif side == "r":
                pos.x = rect.right + radius
            elif side == "t":
                pos.y = rect.top - radius
            else:
                pos.y = rect.bottom + radius


def scaled(pts, c, s, off=(0, 0)):
    return [c + (p - c) * s + V(off) for p in pts]


def draw_rock(surf, c, r, rng, base=(140, 126, 108), shadow=True):
    c = V(c)
    n = rng.randint(8, 12)
    squash = rng.uniform(0.65, 0.9)
    pts = []
    for k in range(n):
        a = k * math.tau / n + rng.uniform(-0.18, 0.18)
        pts.append(c + V(math.cos(a), math.sin(a) * squash) * r * rng.uniform(0.78, 1.08))
    if shadow:
        blit_center(surf, soft_blob(int(r * 2.5), int(r * 1.7), 120), c + SHADOW_DIR * r * 0.45)
    aa_poly(surf, shade(base, 0.58), pts)
    aa_poly(surf, base, scaled(pts, c, 0.9, LIGHT_DIR * r * 0.08))
    aa_poly(surf, shade(base, 1.14), scaled(pts, c, 0.55, LIGHT_DIR * r * 0.32))
    aa_poly(surf, shade(base, 1.26), scaled(pts, c, 0.22, LIGHT_DIR * r * 0.45))
    for _ in range(rng.randint(0, 2)):
        a = c + V(rng.uniform(-0.4, 0.4), rng.uniform(-0.3, 0.3)) * r
        b = a + V(rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5)) * r
        pygame.draw.aaline(surf, shade(base, 0.6), a, b)
    return pts


def draw_shrub(surf, c, r, rng):
    c = V(c)
    blit_center(surf, soft_blob(int(r * 2.4), int(r * 1.8), 100), c + SHADOW_DIR * r * 0.5)
    for _ in range(rng.randint(7, 12)):
        a = rng.uniform(0, math.tau)
        d = V(math.cos(a), math.sin(a))
        end = c + d * r * rng.uniform(0.6, 1.0)
        mid = c + d * r * 0.5 + V(-d.y, d.x) * rng.uniform(-4, 4)
        pygame.draw.lines(surf, (98, 80, 58), False, [c, mid, end], 2)
        pygame.draw.aaline(surf, (120, 100, 72), mid, mid + d.rotate(rng.choice((-40, 40))) * r * 0.35)
    for _ in range(rng.randint(26, 44)):
        p = c + V(1, 0).rotate(rng.uniform(0, 360)) * r * 0.9 * math.sqrt(rng.random())
        col = mix((82, 98, 50), (150, 150, 86), rng.random())
        if rng.random() < 0.2:
            col = (170, 150, 104)          # dried leaves
        aa_circle(surf, col, p, rng.randint(2, 4))
    for _ in range(8):                     # sunlit tips
        p = c + V(1, 0).rotate(rng.uniform(180, 300)) * r * rng.uniform(0.3, 0.8)
        aa_circle(surf, (176, 178, 110), p, 2)


def draw_grass_tuft(surf, c, rng):
    c = V(c)
    for _ in range(rng.randint(6, 11)):
        a = rng.uniform(-math.pi * 0.95, -math.pi * 0.05)
        L = rng.uniform(6, 15)
        col = mix((168, 146, 92), (212, 192, 132), rng.random())
        pygame.draw.aaline(surf, col, c, c + V(math.cos(a), math.sin(a)) * L)


def build_desert_bg(st):
    """Returns (texture, obstacles) - obstacles are (centre, radius) circles for big rocks and cacti."""
    rng = random.Random(st["seed"])  # fixed seed so the map is the same every playthrough
    obstacles = []
    bg = opaque_surface((WORLD_W, WORLD_H))
    bg.fill(shade(st["sand"], 0.8))
    tint_noise(bg, rng, (520, 200, 70, 22), (96, 82, 58))

    # Dune slopes: broad soft light / shadow bands.
    for _ in range(34):
        w, h = rng.randint(380, 760), rng.randint(110, 220)
        x, y = rng.randint(-200, WORLD_W), rng.randint(-100, WORLD_H)
        blit_center(bg, soft_blob(w, h, 30, (255, 240, 210)), (x, y))
        blit_center(bg, soft_blob(w, h // 2, 26, (110, 80, 45)), (x + 40, y + h * 0.55))

    # Gravel plains (reg) - darker stony patches.
    for _ in range(18):
        x, y = rng.randint(0, WORLD_W), rng.randint(0, WORLD_H)
        blit_center(bg, soft_blob(rng.randint(200, 420), rng.randint(140, 260), 38, (90, 75, 60)), (x, y))
        for _ in range(140):
            p = V(x, y) + V(rng.gauss(0, 90), rng.gauss(0, 60))
            col = mix((120, 106, 92), (176, 160, 138), rng.random())
            aa_circle(bg, shade(col, 0.6), p + (1, 1), rng.randint(1, 2))
            aa_circle(bg, col, p, rng.randint(1, 2))

    # Wind ripples: wavy, roughly parallel lines with a lit crest and a shaded trough.
    rip = pygame.Surface((WORLD_W, WORLD_H), pygame.SRCALPHA)
    for _ in range(300):
        cx, cy = rng.randint(-100, WORLD_W), rng.randint(-50, WORLD_H)
        slope = rng.uniform(-0.18, 0.18)
        phase = rng.uniform(0, 10)
        for k in range(rng.randint(5, 13)):
            y0 = cy + k * rng.uniform(9, 13)
            x0 = cx + rng.uniform(-30, 30)
            length = rng.randint(70, 260)
            pts = [(x0 + s, y0 + math.sin(s * 0.03 + k * 0.5 + phase) * 6 + s * slope)
                   for s in range(0, length, 8)]
            if len(pts) < 2:
                continue
            a = rng.randint(22, 48)
            pygame.draw.lines(rip, (255, 246, 222, a), False, pts, 2)
            pygame.draw.lines(rip, (120, 88, 50, a - 6), False, [(x, y + 2.5) for x, y in pts], 1)
    bg.blit(rip, (0, 0))
    add_grain(bg, rng, 12)

    # Pebbles.
    for _ in range(1300):
        p = V(rng.randint(0, WORLD_W), rng.randint(0, WORLD_H))
        col = mix((132, 116, 98), (196, 178, 150), rng.random())
        r = rng.choice((1, 1, 1, 2, 2, 3))
        aa_circle(bg, shade(col, 0.55), p + (1, 1), r)
        aa_circle(bg, col, p, r)
    for _ in range(80):
        draw_grass_tuft(bg, (rng.randint(0, WORLD_W), rng.randint(0, WORLD_H)), rng)
    # Rock outcrops: a big rock with smaller boulders tumbled around it.
    for _ in range(46):
        c = V(rng.randint(0, WORLD_W), rng.randint(0, WORLD_H))
        base = mix(st["rock"][0], st["rock"][1], rng.random())
        for _ in range(rng.randint(0, 3)):
            draw_rock(bg, c + V(rng.uniform(-50, 50), rng.uniform(-35, 35)), rng.randint(6, 14), rng, base)
        r = rng.randint(14, 36)
        draw_rock(bg, c, r, rng, base)
        obstacles.append((c, r * 0.75))
    for _ in range(40 if st.get("cacti") else 64):
        draw_shrub(bg, (rng.randint(0, WORLD_W), rng.randint(0, WORLD_H)), rng.randint(14, 24), rng)
    if st.get("cacti"):
        for _ in range(70):
            c = V(rng.randint(60, WORLD_W - 60), rng.randint(60, WORLD_H - 60))
            if c.distance_to(V(280, 290)) > 220:
                draw_prickly_pear(bg, c, rng)
        for _ in range(55):
            c = V(rng.randint(60, WORLD_W - 60), rng.randint(60, WORLD_H - 60))
            if c.distance_to(V(280, 290)) > 240:
                r = rng.randint(9, 14)
                draw_saguaro(bg, c, r, rng)
                obstacles.append((c, r))
    return bg, obstacles


def draw_saguaro(surf, c, r, rng):
    """Tall columnar cactus seen from above: ribbed crown, a couple of arms, long shadow."""
    c = V(c)
    for k in range(7):                       # tall plant -> long shadow
        blit_center(surf, soft_blob(int(r * 2), int(r * 2), 55), c + SHADOW_DIR * (r * 0.9 * k))
    green, dark = (66, 112, 62), (40, 74, 44)
    for _ in range(rng.randint(0, 2)):
        d = V(1, 0).rotate(rng.uniform(0, 360))
        arm = c + d * r * 1.7
        capsule(surf, dark, c, arm, r * 1.1)
        capsule(surf, green, c + LIGHT_DIR, arm + LIGHT_DIR, r * 0.8)
        aa_circle(surf, shade(green, 1.2), arm + LIGHT_DIR * 1.5, r * 0.32)
    aa_circle(surf, dark, c, r)
    aa_circle(surf, green, c + LIGHT_DIR * r * 0.12, r * 0.86)
    for k in range(10):
        d = V(1, 0).rotate(k * 36)
        pygame.draw.aaline(surf, dark, c + d * r * 0.2, c + d * r * 0.84)
    for _ in range(18):
        p = c + V(1, 0).rotate(rng.uniform(0, 360)) * r * rng.uniform(0.35, 0.9)
        gfx.pixel(surf, int(p.x), int(p.y), (236, 226, 190))
    aa_circle(surf, (110, 150, 92), c + LIGHT_DIR * r * 0.35, r * 0.24)


def draw_prickly_pear(surf, c, rng):
    c = V(c)
    blit_center(surf, soft_blob(46, 36, 90), c + SHADOW_DIR * 6)
    for _ in range(rng.randint(3, 6)):
        p = c + V(rng.uniform(-14, 14), rng.uniform(-12, 12))
        f = V(1, 0).rotate(rng.uniform(0, 360))
        a, b = rng.uniform(8, 12), rng.uniform(5, 8)
        aa_poly(surf, (52, 86, 46), oriented_ellipse(p, f, a, b, 14))
        aa_poly(surf, (88, 130, 66), oriented_ellipse(p + LIGHT_DIR, f, a - 1.5, b - 1.5, 14))
        for _ in range(5):
            q = p + f * rng.uniform(-a * 0.6, a * 0.6) + V(-f.y, f.x) * rng.uniform(-b * 0.5, b * 0.5)
            gfx.pixel(surf, int(q.x), int(q.y), (232, 220, 150))
        if rng.random() < 0.3:
            aa_circle(surf, (186, 46, 74), p + f * a, 2.5)


FOREST_PALETTES = {
    "tropical": dict(soil=(78, 58, 38), litter=[(120, 84, 44), (96, 70, 40), (70, 92, 40), (140, 100, 50), (58, 80, 36)],
                     moss=(54, 96, 40), path=(140, 98, 60), trunk=(88, 68, 50), conifer=0.0,
                     canopy=[(30, 74, 34), (44, 96, 40), (62, 118, 48), (26, 62, 30)]),
    "temperate": dict(soil=(86, 68, 50), litter=[(176, 98, 40), (150, 110, 52), (120, 80, 40), (198, 152, 62), (104, 72, 44)],
                      moss=(78, 102, 52), path=(126, 104, 78), trunk=(104, 90, 76), conifer=0.4,
                      canopy=[(44, 82, 42), (64, 102, 48), (92, 120, 56), (38, 68, 40)]),
}


def draw_fern(surf, c, r, rng, col):
    c = V(c)
    for k in range(rng.randint(6, 9)):
        a = k * math.tau / 8 + rng.uniform(-0.3, 0.3)
        d = V(math.cos(a), math.sin(a))
        pd = V(-d.y, d.x)
        L = r * rng.uniform(0.7, 1.0)
        pygame.draw.aaline(surf, shade(col, 0.7), c, c + d * L)
        for j in range(3, int(L), 3):
            p = c + d * j
            w = (1 - j / L) * 7 + 1
            leaf = mix(col, (170, 196, 110), rng.random() * 0.35)
            for s in (-1, 1):
                pygame.draw.aaline(surf, leaf, p, p + pd * (w * s) + d * 2)


def draw_trunk(surf, c, r, rng, col):
    c = V(c)
    blit_center(surf, soft_blob(int(r * 3), int(r * 2.4), 130), c + SHADOW_DIR * r * 0.6)
    for _ in range(rng.randint(4, 6)):        # roots
        d = V(1, 0).rotate(rng.uniform(0, 360))
        capsule(surf, shade(col, 0.78), c, c + d * r * rng.uniform(1.5, 2.3), max(3, r * 0.45))
    aa_circle(surf, shade(col, 0.6), c, r)
    aa_circle(surf, col, c + LIGHT_DIR * r * 0.12, r * 0.86)
    for k in (0.62, 0.38):                    # growth rings on the broken top
        gfx.aacircle(surf, int(c.x), int(c.y), int(r * k), shade(col, 0.8))
    aa_circle(surf, shade(col, 1.18), c + LIGHT_DIR * r * 0.35, r * 0.28)


def build_canopy(r, pal, rng, conifer):
    size = int(r * 2.5)
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    c = V(size / 2, size / 2)
    cols = pal["canopy"]
    if conifer:
        for layer in range(4):
            rr = r * (1 - layer * 0.22)
            for k in range(16):
                a = k * math.tau / 16 + layer * 0.3 + rng.uniform(-0.08, 0.08)
                d = V(math.cos(a), math.sin(a))
                pd = V(-d.y, d.x)
                col = shade(cols[3], 0.85 + 0.16 * layer + rng.uniform(-0.05, 0.05))
                pygame.draw.polygon(s, col, [c + pd * (rr * 0.2), c + d * rr, c - pd * (rr * 0.2)])
        pygame.draw.circle(s, shade(cols[3], 1.3), c, r * 0.1)
        return s
    for _ in range(26):                        # dark under-layer of foliage clumps
        p = c + V(1, 0).rotate(rng.uniform(0, 360)) * r * 0.6 * math.sqrt(rng.random())
        pygame.draw.circle(s, shade(cols[0], 0.8), p, r * rng.uniform(0.35, 0.5))
    for _ in range(44):                        # mid clumps
        p = c + V(1, 0).rotate(rng.uniform(0, 360)) * r * 0.55 * math.sqrt(rng.random())
        pygame.draw.circle(s, rng.choice(cols), p + LIGHT_DIR * r * 0.06, r * rng.uniform(0.17, 0.3))
    for _ in range(30):                        # sunlit tops toward the light
        p = c + LIGHT_DIR * r * 0.25 + V(1, 0).rotate(rng.uniform(0, 360)) * r * 0.4 * math.sqrt(rng.random())
        pygame.draw.circle(s, mix(rng.choice(cols), (190, 214, 130), 0.3), p, r * rng.uniform(0.07, 0.14))
    for _ in range(int(r * 4)):                # leaf speckle
        p = c + V(1, 0).rotate(rng.uniform(0, 360)) * r * 0.9 * math.sqrt(rng.random())
        if s.get_at((int(p.x), int(p.y))).a:
            s.set_at((int(p.x), int(p.y)), (*mix(rng.choice(cols), (210, 230, 150), rng.random() * 0.4), 255))
    return s


def build_forest_bg(pal, seed):
    """Returns (texture, trees, obstacles). Canopies are separate sprites drawn above the player."""
    rng = random.Random(seed)
    bg = opaque_surface((WORLD_W, WORLD_H))
    bg.fill(pal["soil"])
    tint_noise(bg, rng, (480, 180, 60, 20), (54, 44, 30))
    for _ in range(46):
        blit_center(bg, soft_blob(rng.randint(160, 420), rng.randint(120, 300), 60, pal["moss"]),
                    (rng.randint(0, WORLD_W), rng.randint(0, WORLD_H)))
    p, d = V(CAR_POS) + (80, 20), V(1, 0.35).normalize()       # a winding dirt trail from the car
    for _ in range(460):
        blit_center(bg, soft_blob(84, 84, 30, pal["path"]), p)
        d = d.rotate(rng.uniform(-10, 10))
        p += d * 9
        if not pygame.Rect(150, 150, WORLD_W - 300, WORLD_H - 300).collidepoint(p):
            d = (V(WORLD_W / 2, WORLD_H / 2) - p).normalize()
    add_grain(bg, rng, 14)
    for _ in range(5200):                     # leaf litter
        q = V(rng.uniform(0, WORLD_W), rng.uniform(0, WORLD_H))
        f = V(1, 0).rotate(rng.uniform(0, 360))
        col = shade(rng.choice(pal["litter"]), rng.uniform(0.8, 1.15))
        aa_poly(bg, col, oriented_ellipse(q, f, rng.uniform(2, 4.5), rng.uniform(1, 2.2), 8))
    for _ in range(500):                      # twigs
        a = V(rng.uniform(0, WORLD_W), rng.uniform(0, WORLD_H))
        pygame.draw.aaline(bg, (62, 46, 32), a, a + V(1, 0).rotate(rng.uniform(0, 360)) * rng.uniform(6, 18))
    obstacles = []
    for _ in range(14):                       # fallen logs
        a = V(rng.uniform(100, WORLD_W - 100), rng.uniform(100, WORLD_H - 100))
        if a.distance_to(V(280, 290)) < 260:
            continue
        b = a + V(1, 0).rotate(rng.uniform(0, 360)) * rng.uniform(70, 130)
        w = rng.uniform(16, 24)
        blit_center(bg, soft_blob(int(abs(b.x - a.x) + w * 2), int(abs(b.y - a.y) + w * 2), 90), a.lerp(b, 0.5) + SHADOW_DIR * 6)
        capsule(bg, (60, 44, 32), a, b, w)
        capsule(bg, (98, 76, 54), a + LIGHT_DIR * 2, b + LIGHT_DIR * 2, w * 0.7)
        for k in range(8):
            q = a.lerp(b, rng.random())
            pygame.draw.aaline(bg, (70, 52, 38), q, q + (b - a).normalize() * rng.uniform(8, 20))
        aa_circle(bg, (150, 118, 80), b, w / 2 - 1)
        gfx.aacircle(bg, int(b.x), int(b.y), int(w / 4), (110, 84, 58))
        for k in range(3):
            if rng.random() < 0.6:
                aa_circle(bg, pal["moss"], a.lerp(b, rng.random()) + V(rng.uniform(-3, 3), rng.uniform(-3, 3)), 4)
            obstacles.append((a.lerp(b, k / 2), w / 2))
    for _ in range(26):                       # mossy boulders
        c = V(rng.randint(0, WORLD_W), rng.randint(0, WORLD_H))
        if c.distance_to(V(280, 290)) < 240:
            continue
        r = rng.randint(14, 28)
        draw_rock(bg, c, r, rng, mix((104, 100, 92), (130, 126, 116), rng.random()))
        for _ in range(14):
            aa_circle(bg, mix(pal["moss"], (120, 150, 70), rng.random()),
                      c + LIGHT_DIR * r * 0.3 + V(rng.uniform(-r, r), rng.uniform(-r, r)) * 0.45, rng.randint(1, 3))
        obstacles.append((c, r * 0.75))
    for _ in range(90):
        draw_fern(bg, (rng.randint(0, WORLD_W), rng.randint(0, WORLD_H)), rng.randint(14, 24), rng, pal["moss"])
    trees = []
    for _ in range(400):
        if len(trees) >= 78:
            break
        c = V(rng.randint(60, WORLD_W - 60), rng.randint(60, WORLD_H - 60))
        if c.distance_to(V(280, 290)) < 260 or any(c.distance_to(t["pos"]) < 150 for t in trees):
            continue
        conifer = rng.random() < pal["conifer"]
        canopy = rng.randint(60, 95)
        trunk = rng.randint(10, 16)
        blit_center(bg, soft_blob(int(canopy * 2.2), int(canopy * 2), 80), c + SHADOW_DIR * canopy * 0.55)
        draw_trunk(bg, c, trunk, rng, pal["trunk"])
        trees.append(dict(pos=c, trunk=trunk, canopy=canopy, sprite=build_canopy(canopy, pal, rng, conifer),
                          sway=rng.uniform(0, 10), hidden=None))
        obstacles.append((c, trunk))
    return bg, trees, obstacles


def draw_car_top(s, c):
    """Red 4x4 seen from above, nose pointing right. Painted straight onto the ground texture."""
    c = V(c)
    blit_center(s, soft_blob(142, 70, 130), c + (7, 8))
    for dx in (-38, 38):
        for dy in (-28, 28):
            pygame.draw.rect(s, (22, 22, 24), pygame.Rect(0, 0, 26, 11).move(c.x + dx - 13, c.y + dy - 5.5),
                             border_radius=4)
    body = pygame.Rect(0, 0, 134, 60)
    body.center = c
    red = (178, 44, 36)
    pygame.draw.rect(s, shade(red, 0.55), body, border_radius=16)
    pygame.draw.rect(s, red, body.inflate(-4, -4), border_radius=14)
    pygame.draw.rect(s, shade(red, 1.12), body.inflate(-16, -16), border_radius=10)
    # hood crease + grille side
    pygame.draw.aaline(s, shade(red, 0.75), (c.x + 30, c.y - 18), (c.x + 62, c.y - 16))
    pygame.draw.aaline(s, shade(red, 0.75), (c.x + 30, c.y + 18), (c.x + 62, c.y + 16))
    # windshield, roof, rear glass
    aa_poly(s, (34, 46, 60), [(c.x + 14, c.y - 24), (c.x + 26, c.y - 21), (c.x + 26, c.y + 21), (c.x + 14, c.y + 24)])
    pygame.draw.aaline(s, (120, 150, 175), (c.x + 17, c.y - 18), (c.x + 23, c.y + 4))
    roof = pygame.Rect(c.x - 40, c.y - 23, 54, 46)
    pygame.draw.rect(s, shade(red, 0.95), roof, border_radius=6)
    for x in range(int(roof.left) + 6, int(roof.right) - 3, 10):
        pygame.draw.line(s, (40, 40, 44), (x, roof.top + 3), (x, roof.bottom - 3), 2)
    pygame.draw.rect(s, (40, 40, 44), roof.inflate(-6, -6), 2, border_radius=4)
    pygame.draw.rect(s, (60, 82, 46), (c.x - 30, c.y - 9, 14, 18), border_radius=2)   # jerry can
    aa_poly(s, (34, 46, 60), [(c.x - 52, c.y - 21), (c.x - 44, c.y - 22), (c.x - 44, c.y + 22), (c.x - 52, c.y + 21)])
    # lights + mirrors
    for dy in (-22, 22):
        pygame.draw.rect(s, (246, 240, 210), (c.x + 62, c.y + dy - 4, 4, 8), border_radius=2)
        pygame.draw.rect(s, (140, 16, 16), (c.x - 67, c.y + dy - 4, 3, 8))
        pygame.draw.rect(s, shade(red, 0.6), (c.x + 10, c.y + (dy * 1.45) - 3, 7, 6), border_radius=2)


def draw_cave(s, c, base=(124, 108, 92)):
    rng = random.Random(21)
    c = V(c)
    blit_center(s, soft_blob(330, 190, 150), c + (16, 18))
    for off, r in (((-90, -10), 62), ((85, -18), 66), ((0, -50), 84), ((-40, 30), 50), ((52, 28), 52)):
        draw_rock(s, c + off, r, rng, mix(base, (150, 134, 114), rng.random()), shadow=False)
    # Mouth: concentric ellipses fading to black.
    mouth = c + (0, 26)
    for i in range(14):
        t = i / 13
        w, h = lerp(118, 40, t), lerp(78, 26, t)
        pygame.draw.ellipse(s, mix((58, 46, 38), (4, 2, 2), t ** 0.7), (mouth.x - w / 2, mouth.y - h / 2, w, h))
    # Sand spilling out in front.
    blit_center(s, soft_blob(140, 40, 120, (226, 200, 150)), c + (0, 70))
    for _ in range(30):
        p = c + V(rng.uniform(-110, 110), rng.uniform(40, 90))
        aa_circle(s, mix((120, 104, 88), (170, 152, 128), rng.random()), p, rng.randint(1, 3))


HOUSE_WALL_Y = 96              # the back wall's face ends here and the floor begins (3/4 view)
HOUSE_BOUNDS = pygame.Rect(80, 96, 940, 574)
HOUSE_SCALE = 1.9              # indoors the camera is closer: people are drawn to the furniture's scale
HOUSE_RADIUS = 20


def draw_window(s, r, rng):
    """Back-wall window: frame, view of sky and dunes, mullions, sill, curtains."""
    frame = r.inflate(12, 12)
    pygame.draw.rect(s, (170, 160, 146), frame.move(0, 2), border_radius=3)
    pygame.draw.rect(s, (238, 234, 226), frame, border_radius=3)
    view = vertical_gradient(r.w, r.h, [(0, (112, 170, 226)), (0.62, (196, 222, 240)), (1, (236, 228, 206))])
    hills = [(x, r.h * 0.72 - math.sin(x * 0.05 + 1) * 4 - math.sin(x * 0.13) * 2) for x in range(0, r.w + 1, 4)]
    pygame.draw.polygon(view, (214, 182, 134), hills + [(r.w, r.h), (0, r.h)])
    near = [(x, r.h * 0.86 - math.sin(x * 0.07 + 3) * 3) for x in range(0, r.w + 1, 4)]
    pygame.draw.polygon(view, (226, 196, 146), near + [(r.w, r.h), (0, r.h)])
    pygame.draw.circle(view, (255, 248, 220), (int(r.w * 0.78), int(r.h * 0.28)), 6)
    s.blit(view, r)
    glare = pygame.Surface(r.size, pygame.SRCALPHA)
    for k in range(3):
        x0 = 10 + k * 16
        pygame.draw.polygon(glare, (255, 255, 255, 40 - k * 10), [(x0, 0), (x0 + 12, 0), (x0 - 20, r.h), (x0 - 32, r.h)])
    s.blit(glare, r)
    pygame.draw.rect(s, (238, 234, 226), (r.centerx - 2, r.top, 4, r.h))
    pygame.draw.rect(s, (238, 234, 226), (r.left, r.top + r.h * 0.45, r.w, 3))
    pygame.draw.rect(s, (150, 140, 128), r, 1)
    sill = pygame.Rect(frame.left - 8, frame.bottom, frame.w + 16, 6)
    pygame.draw.rect(s, (120, 110, 98), sill.move(0, 3))
    pygame.draw.rect(s, (246, 242, 234), sill, border_radius=2)
    pygame.draw.line(s, (90, 74, 60), (frame.left - 22, frame.top - 6), (frame.right + 22, frame.top - 6), 3)   # rod
    for side in (-1, 1):                     # curtains, gathered at the sides
        x0 = frame.left - 20 if side < 0 else frame.right + 2
        w = 18
        for j in range(5):
            col = shade((176, 70, 56), 0.82 + 0.1 * (j % 2) + 0.04 * j)
            x = x0 + j * w / 5
            pts = [(x, frame.top - 6), (x + w / 5 + 1, frame.top - 6),
                   (x + w / 5 + 1 + side * 2, frame.bottom + 14), (x + side * 2, frame.bottom + 14)]
            pygame.draw.polygon(s, col, pts)
        pygame.draw.line(s, (210, 170, 90), (x0, frame.top + 30), (x0 + w, frame.top + 30), 2)    # tie-back


def build_house():
    """Static part of the 3/4-view room: back wall (windows, wainscot, clock, pegboard), wall tops,
    plank floor, rug and daylight. Furniture is drawn per frame so people can walk in front of / behind it."""
    rng = random.Random(3)
    s = opaque_surface((WIDTH, HEIGHT))
    s.fill((34, 28, 24))
    room = pygame.Rect(80, HOUSE_WALL_Y, 940, 670 - HOUSE_WALL_Y)
    floor = opaque_surface(room.size)
    ph = 26
    for y in range(0, room.h, ph):
        x = -rng.randint(0, 200)
        while x < room.w:
            L = rng.randint(150, 320)
            base = mix((160, 112, 72), (196, 148, 100), rng.random())
            pygame.draw.rect(floor, base, (x, y, L, ph))
            for g in range(rng.randint(3, 6)):
                gy = y + rng.uniform(3, ph - 3)
                col = shade(base, rng.uniform(0.84, 0.93))
                pts = [(x + k, gy + math.sin(k * 0.04 + g * 2) * 1.6) for k in range(0, L, 10)]
                if len(pts) > 1:
                    pygame.draw.aalines(floor, col, False, pts)
            if rng.random() < 0.18:
                kx, ky = x + rng.uniform(20, L - 20), y + ph / 2
                pygame.draw.ellipse(floor, shade(base, 0.7), (kx - 6, ky - 3, 12, 6))
                pygame.draw.ellipse(floor, shade(base, 0.82), (kx - 10, ky - 5, 20, 10), 1)
            pygame.draw.line(floor, shade(base, 0.58), (x, y), (x, y + ph - 1))
            x += L
        pygame.draw.line(floor, (88, 60, 38), (0, y + ph - 1), (room.w, y + ph - 1))
    add_grain(floor, rng, 10)
    s.blit(floor, room)

    # back wall face: plaster, crown moulding, wainscot panels, baseboard
    wall = pygame.Rect(80, 6, 940, HOUSE_WALL_Y - 6)
    s.blit(vertical_gradient(wall.w, wall.h, [(0, (210, 198, 178)), (1, (236, 228, 212))]), wall)
    tint_noise(s, rng, (40, 12), (14, 12, 10), wall)
    pygame.draw.rect(s, (246, 242, 232), (80, 6, 940, 5))
    pygame.draw.line(s, (196, 186, 168), (80, 11), (1020, 11))
    wain = pygame.Rect(80, HOUSE_WALL_Y - 36, 940, 36)
    pygame.draw.rect(s, (132, 92, 60), wain)
    pygame.draw.rect(s, (168, 120, 80), (80, wain.top, 940, 4))
    for x in range(86, 1016, 58):
        pygame.draw.rect(s, (118, 82, 52), (x + 4, wain.top + 9, 48, 18), border_radius=2)
        pygame.draw.line(s, (150, 108, 72), (x + 4, wain.top + 27), (x + 52, wain.top + 27))
    pygame.draw.rect(s, (86, 58, 38), (80, HOUSE_WALL_Y - 6, 940, 6))

    for wx in (360, 490):
        draw_window(s, pygame.Rect(wx, 20, 100, 44), rng)
    # wall clock
    c = V(318, 32)
    blit_center(s, soft_blob(30, 30, 90), c + (3, 4))
    aa_circle(s, (70, 50, 36), c, 15)
    aa_circle(s, (250, 246, 236), c, 12)
    for k in range(12):
        d = V(0, -1).rotate(k * 30)
        pygame.draw.aaline(s, (60, 50, 44), c + d * 9, c + d * 11)
    pygame.draw.line(s, (30, 26, 24), c, c + V(0, -8), 2)
    pygame.draw.line(s, (30, 26, 24), c, c + V(6, 2), 2)
    # contact shadow where the floor meets the walls
    ao = pygame.Surface(room.size, pygame.SRCALPHA)
    for i in range(26):
        a = int(120 * (1 - i / 26) ** 2)
        pygame.draw.line(ao, (0, 0, 0, a), (0, i), (room.w, i))
        pygame.draw.line(ao, (0, 0, 0, a // 2), (i, 0), (i, room.h))
        pygame.draw.line(ao, (0, 0, 0, a // 2), (room.w - 1 - i, 0), (room.w - 1 - i, room.h))
    s.blit(ao, room)

    rug = pygame.Rect(400, 220, 300, 190)
    pygame.draw.rect(s, (118, 34, 34), rug, border_radius=4)
    pygame.draw.rect(s, (196, 156, 94), rug.inflate(-14, -14), 3)
    pygame.draw.rect(s, (40, 44, 82), rug.inflate(-30, -30))
    pygame.draw.rect(s, (148, 46, 40), rug.inflate(-44, -44))
    cx, cy = rug.center
    for k, col in enumerate(((196, 156, 94), (40, 44, 82), (226, 206, 160))):
        d = 70 - k * 22
        aa_poly(s, col, [(cx, cy - d * 0.7), (cx + d, cy), (cx, cy + d * 0.7), (cx - d, cy)])
    for x in range(rug.left + 2, rug.right, 6):     # fringe
        pygame.draw.line(s, (230, 220, 196), (x, rug.top - 6), (x, rug.top))
        pygame.draw.line(s, (230, 220, 196), (x, rug.bottom), (x, rug.bottom + 6))
    tint_noise(s, rng, (20, 6), (28, 22, 18), rug)

    # daylight through the windows, softened (drawn small, smoothly scaled up)
    light = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    light.fill((255, 236, 190, 0))
    for wx in (360, 490):
        pts = [(wx, HOUSE_WALL_Y), (wx + 100, HOUSE_WALL_Y), (wx + 200, 380), (wx + 90, 380)]
        pygame.draw.polygon(light, (255, 236, 190, 46), pts)
    small = pygame.transform.smoothscale(light, (WIDTH // 8, HEIGHT // 8))      # blur: shrink, then grow in steps
    while small.get_width() * 2 <= WIDTH:
        small = pygame.transform.smoothscale(small, (small.get_width() * 2, small.get_height() * 2))
    s.blit(pygame.transform.smoothscale(small, (WIDTH, HEIGHT)), (0, 0))
    blit_center(s, radial_gradient(70, (255, 214, 150), 80, 0), (316, 60))      # bedside lamp on the wall

    # tops of the cut-away side and front walls
    cap = (214, 204, 186)
    for r in (pygame.Rect(40, 0, 40, HEIGHT), pygame.Rect(1020, 0, 40, HEIGHT), pygame.Rect(40, 0, 1020, 6),
              pygame.Rect(40, 670, 1020, 30)):
        pygame.draw.rect(s, cap, r)
    pygame.draw.line(s, (150, 140, 124), (80, 6), (80, 670), 2)
    pygame.draw.line(s, (150, 140, 124), (1020, 6), (1020, 670), 2)
    pygame.draw.line(s, (150, 140, 124), (80, 670), (1020, 670), 2)
    # front door: opening in the front wall, door swung open, sunlight outside
    gap = pygame.Rect(500, 670, 100, 30)
    s.blit(vertical_gradient(gap.w, gap.h, [(0, (150, 110, 70)), (0.3, (236, 214, 170)), (1, (250, 236, 200))]), gap)
    aa_poly(s, (126, 84, 52), [(600, 670), (612, 670), (650, 646), (638, 646)])
    aa_poly(s, (104, 68, 42), [(600, 670), (638, 646), (638, 650), (600, 674)])
    mat = pygame.Rect(508, 612, 84, 46)
    pygame.draw.rect(s, (138, 108, 64), mat, border_radius=4)
    for x in range(mat.left + 3, mat.right - 2, 3):
        pygame.draw.line(s, (120, 92, 52), (x, mat.top + 3), (x, mat.bottom - 3))
    pygame.draw.rect(s, (98, 74, 42), mat, 2, border_radius=4)
    return s


def box3(surf, rect, h, top, front, radius=4, shadow=True):
    """A box of height h standing on footprint rect, seen in 3/4 view. Returns (top_face, front_face)."""
    r = pygame.Rect(rect)
    if shadow:
        blit_center(surf, soft_blob(r.w + 14, max(12, r.h // 2 + 10), 130), (r.centerx + 6, r.bottom - 2))
    fr = pygame.Rect(r.x, r.bottom - h, r.w, h)
    tp = pygame.Rect(r.x, r.y - h, r.w, r.h)
    pygame.draw.rect(surf, front, fr, border_bottom_left_radius=radius, border_bottom_right_radius=radius)
    pygame.draw.rect(surf, top, tp, border_radius=radius)
    pygame.draw.line(surf, shade(top, 1.14), (tp.left + 2, tp.bottom - 1), (tp.right - 3, tp.bottom - 1))
    pygame.draw.line(surf, shade(front, 0.7), (fr.left, fr.bottom - 1), (fr.right - 1, fr.bottom - 1))
    return tp, fr


def grain(surf, rect, base, seed, n=6):
    rng = random.Random(seed)
    r = pygame.Rect(rect)
    for k in range(n):
        y = r.top + 3 + (r.h - 6) * (k + rng.random()) / n
        pts = [(x, y + math.sin(x * 0.05 + k) * 1.5) for x in range(r.left + 3, r.right - 3, 8)]
        if len(pts) > 1:
            pygame.draw.aalines(surf, shade(base, 0.86), False, pts)


def house_props(t, pet=None, pet_fed=False):
    """Furniture as (base_y, draw_fn) pairs, so the room can be y-sorted together with the player."""
    out = []
    wood, wood_dark, wood_top = (118, 80, 52), (92, 62, 40), (148, 104, 66)

    def bed(s):
        head = pygame.Rect(104, 30, 186, 72)
        pygame.draw.rect(s, (84, 56, 36), head.move(0, 2), border_top_left_radius=14, border_top_right_radius=14)
        pygame.draw.rect(s, (112, 76, 50), head, border_top_left_radius=14, border_top_right_radius=14)
        for k in range(3):
            pygame.draw.rect(s, (130, 90, 60), (head.left + 12 + k * 58, head.top + 12, 46, 40), border_radius=6)
        tp, fr = box3(s, (108, 100, 178, 74), 22, (238, 234, 226), (100, 68, 44))
        pillow = pygame.Rect(tp.left + 14, tp.top + 4, tp.w - 28, 20)
        pygame.draw.rect(s, (214, 210, 200), pillow.move(0, 2), border_radius=9)
        pygame.draw.rect(s, (250, 248, 244), pillow, border_radius=9)
        pygame.draw.line(s, (226, 222, 214), (pillow.centerx, pillow.top + 4), (pillow.centerx, pillow.bottom - 4))
        blanket = pygame.Rect(tp.left + 2, tp.top + 30, tp.w - 4, tp.h - 30)
        pygame.draw.rect(s, (240, 236, 226), (blanket.left, blanket.top - 6, blanket.w, 8), border_radius=3)
        pygame.draw.rect(s, (104, 76, 140), blanket, border_radius=4)
        drape = [(fr.left + 2, fr.top)] + [(fr.left + 2 + i * (fr.w - 4) / 10, fr.bottom - 4 + math.sin(i * 1.7) * 2.5)
                                           for i in range(11)] + [(fr.right - 2, fr.top)]
        pygame.draw.polygon(s, (82, 58, 112), drape)
        for k in range(4):
            x = blanket.left + 26 + k * 36
            pygame.draw.aaline(s, (126, 98, 166), (x, blanket.top + 4), (x + 10, blanket.bottom - 2))
            pygame.draw.aaline(s, (70, 50, 98), (x + 10, fr.top + 2), (x + 12, fr.bottom - 6))
    out.append((174, bed))

    def nightstand(s):
        tp, fr = box3(s, (296, 108, 40, 36), 34, wood_top, wood)
        pygame.draw.line(s, wood_dark, (fr.left + 3, fr.centery), (fr.right - 4, fr.centery))
        aa_circle(s, (212, 182, 100), (fr.centerx, fr.centery - 7), 2)
        aa_circle(s, (212, 182, 100), (fr.centerx, fr.centery + 7), 2)
        c = V(tp.centerx, tp.centery)
        aa_poly(s, (70, 64, 60), oriented_ellipse(c, V(1, 0), 7, 3, 12))
        pygame.draw.line(s, (90, 84, 78), c, c - V(0, 16), 2)
        blit_center(s, soft_blob(60, 50, 70, (255, 220, 150)), c - V(0, 22))
        aa_poly(s, (232, 210, 160), [c + V(-12, -14), c + V(12, -14), c + V(8, -32), c + V(-8, -32)])
        aa_poly(s, (250, 236, 196), [c + V(-9, -15), c + V(2, -15), c + V(0, -30), c + V(-6, -30)])
    out.append((144, nightstand))

    def chest(s):
        tp, fr = box3(s, (84, 260, 38, 150), 30, (132, 92, 58), (104, 70, 44))
        for y in (tp.top + 20, tp.bottom - 22):
            pygame.draw.rect(s, (70, 70, 74), (tp.left, y, tp.w, 5))
        pygame.draw.line(s, wood_dark, (tp.left + 3, tp.centery), (tp.right - 3, tp.centery))
        grain(s, tp, (132, 92, 58), 5, 3)
        pygame.draw.rect(s, (70, 70, 74), (fr.left + 14, fr.top + 6, 10, 10), border_radius=2)
    out.append((410, chest))

    def chair(rect, back):
        def draw(s):
            r = pygame.Rect(rect)
            if back == "t":
                pygame.draw.rect(s, wood_dark, (r.left + 2, r.top - 46, r.w - 4, 30), border_radius=4)
                pygame.draw.rect(s, wood, (r.left + 5, r.top - 43, r.w - 10, 8), border_radius=3)
            tp, fr = box3(s, r, 18, (150, 106, 68), wood, 3)
            for x in (fr.left + 3, fr.right - 5):
                pygame.draw.rect(s, wood_dark, (x, fr.top, 3, fr.h))
            if back in ("l", "r"):
                x = tp.left if back == "l" else tp.right - 6
                pygame.draw.rect(s, wood_dark, (x, tp.top - 28, 6, tp.h + 26), border_radius=3)
            elif back == "b":
                pygame.draw.rect(s, wood_dark, (tp.left + 2, tp.bottom - 34, tp.w - 4, 26), border_radius=4)
                pygame.draw.rect(s, wood, (tp.left + 5, tp.bottom - 31, tp.w - 10, 7), border_radius=3)
        return draw
    for rect, back in (((412, 296, 32, 38), "l"), ((656, 296, 32, 38), "r"), ((530, 224, 40, 30), "t"),
                       ((530, 376, 40, 30), "b")):
        out.append((rect[1] + rect[3], chair(rect, back)))

    def table(s):
        r = pygame.Rect(450, 260, 200, 110)
        blit_center(s, soft_blob(r.w + 20, r.h // 2 + 20, 120), (r.centerx + 8, r.bottom - 6))
        for x in (r.left + 8, r.right - 14):        # back legs, then the slab, then the front legs
            pygame.draw.rect(s, wood_dark, (x, r.top - 4, 6, 30))
        top = pygame.Rect(r.left, r.top - 30, r.w, r.h)
        pygame.draw.rect(s, (110, 72, 44), top.move(0, 7), border_radius=6)
        pygame.draw.rect(s, (154, 106, 66), top, border_radius=6)
        grain(s, top.inflate(-8, -8), (154, 106, 66), 9, 9)
        for x in (r.left + 8, r.right - 14):
            pygame.draw.rect(s, wood_dark, (x, top.bottom + 4, 6, r.bottom - top.bottom - 4))
        m = pygame.Rect(top.left + 22, top.top + 16, 104, 66)          # map
        blit_center(s, soft_blob(m.w, m.h, 70), V(m.center) + (3, 3))
        aa_poly(s, (232, 220, 186), [m.topleft, (m.right, m.top + 4), m.bottomright, (m.left + 3, m.bottom)])
        for k in range(6):
            pygame.draw.aaline(s, (196, 170, 120), (m.left + 8, m.top + 10 + k * 9), (m.right - 8, m.top + 6 + k * 10))
        pygame.draw.aalines(s, (170, 60, 50), False, [(m.left + 14, m.bottom - 12), (m.left + 40, m.top + 30),
                                                      (m.left + 66, m.top + 36), (m.right - 16, m.top + 14)])
        mug = V(top.right - 38, top.top + 34)       # mug with steam
        pygame.draw.rect(s, (214, 210, 202), (mug.x - 8, mug.y - 6, 16, 14), border_radius=3)
        aa_poly(s, (236, 232, 226), oriented_ellipse(mug - V(0, 6), V(1, 0), 8, 3, 12))
        aa_poly(s, (80, 46, 26), oriented_ellipse(mug - V(0, 6), V(1, 0), 6, 2, 12))
        gfx.aacircle(s, int(mug.x + 10), int(mug.y), 4, (200, 196, 188))
        for j in range(8):                          # soft rising steam
            rise = (t * 0.6 + j / 8) % 1
            q = mug + V(math.sin(t * 2 + j * 1.3) * 3, -8 - rise * 26)
            gfx.filled_circle(s, int(q.x), int(q.y), 2 + int(rise * 3), (255, 255, 255, int(70 * (1 - rise))))
        lan = V(top.right - 36, top.bottom - 24)       # lantern
        blit_center(s, soft_blob(50, 40, 70, (255, 210, 120)), lan - V(0, 10))
        pygame.draw.rect(s, (60, 60, 64), (lan.x - 8, lan.y - 2, 16, 4), border_radius=2)
        pygame.draw.rect(s, (255, 220, 140), (lan.x - 6, lan.y - 18, 12, 16), border_radius=3)
        pygame.draw.rect(s, (60, 60, 64), (lan.x - 7, lan.y - 21, 14, 4), border_radius=2)
        gfx.aacircle(s, int(lan.x), int(lan.y - 24), 4, (60, 60, 64))
    out.append((370, table))

    def terrarium(s):
        """Glass snake terrarium on a cabinet: dry substrate, hide log, branch, water dish, mesh lid + heat lamp."""
        stand = pygame.Rect(640, 150, 140, 30)
        blit_center(s, soft_blob(160, 40, 130), (710 + 6, 178))
        pygame.draw.rect(s, (90, 60, 40), stand)
        for x in (stand.left + 4, stand.centerx + 2):
            pygame.draw.rect(s, (112, 76, 50), (x, stand.top + 4, 64, 22), border_radius=2)
            aa_circle(s, (200, 170, 90), (x + (58 if x < stand.centerx else 6), stand.centery), 2)
        rng = random.Random(31)
        # ---- front glass: the inside seen from the side
        front = pygame.Rect(640, 108, 140, 42)
        s.blit(vertical_gradient(front.w, front.h, [(0, (74, 58, 42)), (1, (110, 84, 56))]), front)
        blit_center(s, soft_blob(70, 40, 90, (255, 190, 110)), (front.right - 30, front.top + 6))   # warm basking spot
        sub = pygame.Rect(front.left, front.bottom - 12, front.w, 12)          # sand / bark substrate
        pygame.draw.rect(s, (186, 146, 98), sub)
        for _ in range(40):
            aa_circle(s, mix((120, 86, 56), (222, 190, 140), rng.random()),
                      (rng.uniform(sub.left + 2, sub.right - 2), rng.uniform(sub.top + 2, sub.bottom - 2)), 1)
        log = pygame.Rect(front.left + 10, front.bottom - 26, 46, 18)          # hollow hide log
        pygame.draw.ellipse(s, (82, 56, 36), log)
        pygame.draw.rect(s, (82, 56, 36), (log.left, log.centery, log.w, log.h // 2 + 1))
        pygame.draw.ellipse(s, (104, 72, 46), log.inflate(-6, -6))
        pygame.draw.ellipse(s, (30, 22, 16), (log.left + 12, log.top + 6, 18, 12))
        for k in range(3):
            pygame.draw.aaline(s, (64, 44, 28), (log.left + 6 + k * 13, log.top + 3), (log.left + 10 + k * 13, log.bottom - 3))
        pygame.draw.line(s, (96, 70, 46), (front.left + 62, front.bottom - 10), (front.right - 30, front.top + 12), 4)  # branch
        pygame.draw.line(s, (126, 94, 62), (front.left + 62, front.bottom - 11), (front.right - 30, front.top + 11), 1)
        pygame.draw.line(s, (96, 70, 46), (front.left + 92, front.bottom - 22), (front.left + 104, front.bottom - 30), 3)
        dish = pygame.Rect(front.right - 40, front.bottom - 16, 30, 9)         # water dish
        pygame.draw.ellipse(s, (120, 120, 126), dish)
        pygame.draw.ellipse(s, (90, 150, 180), dish.inflate(-6, -4))
        for k in range(3):                                                      # small succulent
            pygame.draw.ellipse(s, (88, 140, 70), (front.left + 66 + k * 5, front.bottom - 24 + k % 2 * 3, 6, 14))
        pygame.draw.rect(s, (224, 224, 228), (front.left + 4, front.top + 4, 5, 18), border_radius=2)  # thermometer
        pygame.draw.rect(s, (200, 50, 40), (front.left + 5, front.top + 12, 3, 9))
        glare = pygame.Surface(front.size, pygame.SRCALPHA)                     # glass reflections
        for k, a in ((14, 50), (30, 30)):
            pygame.draw.polygon(glare, (255, 255, 255, a), [(k, 0), (k + 10, 0), (k - 8, front.h), (k - 18, front.h)])
        s.blit(glare, front)
        pygame.draw.line(s, (40, 40, 44), (front.centerx, front.top), (front.centerx, front.bottom), 2)  # sliding doors
        pygame.draw.rect(s, (150, 150, 156), (front.centerx - 3, front.centery - 2, 6, 4))
        # ---- top: looking down through the mesh lid
        top = pygame.Rect(640, 28, 140, 80)
        pygame.draw.rect(s, (176, 136, 90), top)
        for _ in range(70):
            aa_circle(s, mix((112, 80, 52), (220, 186, 136), rng.random()),
                      (rng.uniform(top.left + 3, top.right - 3), rng.uniform(top.top + 3, top.bottom - 3)), 1)
        pygame.draw.ellipse(s, (88, 60, 40), (top.left + 10, top.top + 46, 50, 22))             # hide log from above
        pygame.draw.ellipse(s, (112, 80, 52), (top.left + 14, top.top + 49, 42, 14))
        pygame.draw.ellipse(s, (120, 120, 126), (top.right - 42, top.top + 50, 30, 20))         # dish
        pygame.draw.ellipse(s, (96, 156, 186), (top.right - 38, top.top + 53, 22, 13))
        pygame.draw.line(s, (100, 72, 48), (top.left + 60, top.bottom - 14), (top.right - 26, top.top + 16), 4)
        if pet:
            pose = SnakePose(coil_spine(V(710, 62) + (math.sin(t * 0.5) * 18, 0), t * 0.3, pet["length"] * 0.55, 20,
                                        17, t), pet["width"] * 0.6)
            pose.draw(s, pet, t, tongue=(t % 3) < 0.3)
        mesh = pygame.Surface(top.size, pygame.SRCALPHA)                        # metal mesh lid
        for x in range(0, top.w, 5):
            pygame.draw.line(mesh, (30, 30, 34, 70), (x, 0), (x, top.h))
        for y in range(0, top.h, 5):
            pygame.draw.line(mesh, (30, 30, 34, 70), (0, y), (top.w, y))
        s.blit(mesh, top)
        lamp = V(top.right - 30, top.top + 22)                                  # heat lamp dome, glowing
        blit_center(s, soft_blob(70, 60, 90, (255, 170, 80)), lamp)
        aa_circle(s, (60, 60, 66), lamp, 15)
        aa_circle(s, (110, 110, 118), lamp + V(-2, -2), 12)
        aa_circle(s, (255, 196, 110), lamp, 5)
        pygame.draw.rect(s, (236, 236, 228), (top.left + 10, top.top + 8, 64, 6), border_radius=3)   # UV tube
        pygame.draw.rect(s, (60, 60, 66), (top.left + 8, top.top + 7, 68, 8), 1, border_radius=3)
        for r in (top, front):
            pygame.draw.rect(s, (24, 26, 30), r, 3)
    out.append((180, terrarium))

    def shelf(s):
        tp, fr = box3(s, (850, 100, 110, 30), 78, (128, 88, 56), (96, 64, 40))
        rng = random.Random(12)
        for row in range(3):
            y0 = fr.top + 4 + row * 25
            pygame.draw.rect(s, (52, 36, 26), (fr.left + 5, y0, fr.w - 10, 21))
            x = fr.left + 6
            while x < fr.right - 12:
                w = rng.randint(4, 8)
                h = rng.randint(13, 20)
                col = rng.choice(((150, 44, 40), (44, 84, 124), (54, 114, 74), (184, 152, 80), (94, 62, 112),
                                  (206, 200, 184)))
                pygame.draw.rect(s, col, (x, y0 + 21 - h, w, h))
                pygame.draw.line(s, shade(col, 1.3), (x + 1, y0 + 23 - h), (x + 1, y0 + 19))
                x += w + 1
            pygame.draw.rect(s, (128, 88, 56), (fr.left + 3, y0 + 21, fr.w - 6, 4))
    out.append((130, shelf))

    def plant(c):
        c = V(c)

        def draw(s):
            blit_center(s, soft_blob(46, 18, 120), c + (5, 4))
            pts = [c + V(-15, -26), c + V(15, -26), c + V(11, 0), c + V(-11, 0)]
            aa_poly(s, (140, 72, 46), pts)
            aa_poly(s, (166, 92, 60), [c + V(-13, -26), c + V(-2, -26), c + V(-3, 0), c + V(-9, 0)])
            aa_poly(s, (120, 62, 40), oriented_ellipse(c - V(0, 26), V(1, 0), 16, 5, 16))
            aa_poly(s, (70, 48, 32), oriented_ellipse(c - V(0, 26), V(1, 0), 13, 3.5, 16))
            rng = random.Random(int(c.x))
            for k in range(11):
                a = -90 + rng.uniform(-70, 70) + math.sin(t * 0.8 + k) * 2
                d = V(1, 0).rotate(a)
                L = rng.uniform(24, 40)
                base = c - V(0, 28)
                col = mix((40, 100, 50), (96, 156, 72), rng.random())
                aa_poly(s, col, oriented_ellipse(base + d * (L * 0.55), d, L * 0.5, 5, 12))
                pygame.draw.aaline(s, shade(col, 0.7), base + d * 3, base + d * (L * 0.95))
        return draw
    for pc in ((122, 640), (978, 640), (978, 136)):
        out.append((pc[1], plant(pc)))
    return out


ARENAS = {
    "cave": dict(seed=11, dark=(26, 21, 19), dark_tint=(54, 44, 38), floor=(60, 50, 41), tint=(52, 44, 34),
                 wall=((70, 60, 52), (98, 86, 74))),
    "canyon": dict(seed=41, dark=(74, 40, 30), dark_tint=(60, 36, 28), floor=(150, 100, 66), tint=(62, 44, 30),
                   wall=((146, 86, 62), (184, 118, 86))),
}


def build_arena(arena, kind):
    cfg = ARENAS[kind]
    rng = random.Random(cfg["seed"])
    s = opaque_surface((WIDTH, HEIGHT))
    s.fill(cfg["dark"])
    tint_noise(s, rng, (260, 90, 30, 10), cfg["dark_tint"])
    floor = opaque_surface(arena.size)
    floor.fill(cfg["floor"])
    tint_noise(floor, rng, (220, 80, 26, 9), cfg["tint"])
    for _ in range(26):                         # trampled dusty patches
        blit_center(floor, soft_blob(rng.randint(120, 260), rng.randint(80, 160), 18, (190, 160, 120)),
                    (rng.randint(0, arena.w), rng.randint(0, arena.h)))
    add_grain(floor, rng, 12)
    for _ in range(500):
        p = (rng.uniform(0, arena.w), rng.uniform(0, arena.h))
        col = mix(shade(cfg["floor"], 1.1), shade(cfg["floor"], 1.9), rng.random())
        aa_circle(floor, col, p, rng.choice((1, 1, 2)))
    for _ in range(18):                         # cracks
        p = V(rng.uniform(0, arena.w), rng.uniform(0, arena.h))
        pts = [V(p)]
        for _ in range(rng.randint(3, 7)):
            p += V(rng.uniform(-22, 22), rng.uniform(-22, 22))
            pts.append(V(p))
        pygame.draw.aalines(floor, shade(cfg["floor"], 0.55), False, pts)
    for _ in range(9):                          # old bones
        a = V(rng.uniform(40, arena.w - 40), rng.uniform(40, arena.h - 40))
        b = a + V(1, 0).rotate(rng.uniform(0, 360)) * rng.uniform(14, 26)
        capsule(floor, (196, 186, 162), a, b, 3)
        for e in (a, b):
            aa_circle(floor, (214, 204, 182), e, 3)
    mask = pygame.Surface(arena.size, pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=60)
    tex = pygame.Surface(arena.size, pygame.SRCALPHA)
    tex.blit(floor, (0, 0))
    tex.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    s.blit(tex, arena)
    inner = pygame.Surface(arena.size, pygame.SRCALPHA)
    for i in range(30):
        pygame.draw.rect(inner, (0, 0, 0, int(140 * (1 - i / 30) ** 2)), inner.get_rect().inflate(-2 * i, -2 * i),
                         1, border_radius=max(0, 60 - i))
    s.blit(inner, arena)
    # cave walls: boulders along the edge of the floor
    edge = []
    for x in range(arena.left + 40, arena.right - 30, 46):
        edge += [(x, arena.top - 6), (x + 20, arena.bottom + 8)]
    for y in range(arena.top + 40, arena.bottom - 30, 46):
        edge += [(arena.left - 8, y), (arena.right + 8, y + 18)]
    for c in edge:
        draw_rock(s, V(c) + (rng.uniform(-8, 8), rng.uniform(-8, 8)), rng.randint(16, 32), rng,
                  mix(cfg["wall"][0], cfg["wall"][1], rng.random()))
    for c in ((30, 30), (WIDTH - 40, 40), (34, HEIGHT - 36), (WIDTH - 30, HEIGHT - 30), (WIDTH / 2, 26)):
        draw_rock(s, c, rng.randint(26, 40), rng, cfg["wall"][0])
    return s


def build_beam(radius=440, spread=0.5):
    """Flashlight cone pointing right, lamp at the centre. Alpha = light intensity, RGB = warm glow."""
    res = 4
    n = radius * 2 // res
    small = pygame.Surface((n, n), pygame.SRCALPHA)
    c = n / 2
    warm = (255, 214, 150)
    for y in range(n):
        for x in range(n):
            dx, dy = x + 0.5 - c, y + 0.5 - c
            d = math.hypot(dx, dy) / c
            if d >= 1:
                continue
            ang = abs(math.atan2(dy, dx))
            cone = 1 - smoothstep(spread * 0.45, spread, ang)
            radial = 1 - smoothstep(0.3, 1.0, d)
            lamp = 1 - smoothstep(0.0, 0.08, d)
            i = clamp(max(cone * radial * (0.8 + 0.4 * (1 - d)), lamp * 0.9), 0, 1)
            if i <= 0:
                continue
            g = i * 0.2 * (0.6 + 0.4 * cone)
            small.set_at((x, y), (int(warm[0] * g), int(warm[1] * g), int(warm[2] * g), int(255 * i)))
    return pygame.transform.smoothscale(small, (radius * 2, radius * 2))


def build_vignette(strength=170):
    sw, sh = WIDTH // 10, HEIGHT // 10
    small = pygame.Surface((sw, sh), pygame.SRCALPHA)
    for y in range(sh):
        for x in range(sw):
            nx, ny = (x + 0.5) / sw * 2 - 1, (y + 0.5) / sh * 2 - 1
            d = math.hypot(nx * 0.92, ny)
            small.set_at((x, y), (0, 0, 0, int(strength * smoothstep(0.6, 1.5, d) ** 1.2)))
    return pygame.transform.smoothscale(small, (WIDTH, HEIGHT))


def vertical_gradient(w, h, stops):
    """stops: [(t, color), ...] with t from 0 (top) to 1 (bottom)."""
    s = opaque_surface((w, h))
    for y in range(h):
        t = y / max(1, h - 1)
        for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
            if t0 <= t <= t1:
                s.fill(mix(c0, c1, (t - t0) / (t1 - t0)), (0, y, w, 1))
                break
    return s


def periodic_ridge(rng, base_y, amps):
    comps = [(k, a, rng.uniform(0, math.tau)) for k, a in amps]
    return lambda x: base_y - sum(a * math.sin(math.tau * k * x / WIDTH + ph) for k, a, ph in comps)


def build_drive_layers():
    rng = random.Random(5)
    sky = vertical_gradient(WIDTH, HEIGHT, [(0, (44, 52, 104)), (0.28, (122, 92, 132)),
                                            (0.48, (236, 146, 96)), (0.62, (252, 196, 128)), (1, (252, 196, 128))])
    layers = []
    for base_y, amps, col, rim, speed in (
            (330, [(2, 28), (3, 18), (7, 10), (13, 5), (29, 2)], (150, 104, 128), None, 25),
            (372, [(3, 20), (5, 12), (11, 6), (23, 3)], (178, 118, 92), None, 80),
            (412, [(2, 10), (4, 8), (9, 4)], (214, 164, 108), (246, 202, 146), 230)):
        h = periodic_ridge(rng, base_y, amps)
        surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        ridge = [(x, h(x)) for x in range(0, WIDTH + 1, 5)]
        pygame.draw.polygon(surf, col, ridge + [(WIDTH, HEIGHT), (0, HEIGHT)])
        gfx.aapolygon(surf, ipts(ridge + [(WIDTH, HEIGHT), (0, HEIGHT)]), col)
        if rim:
            pygame.draw.aalines(surf, rim, False, ridge)
            pygame.draw.lines(surf, rim, False, [(x, y + 1) for x, y in ridge], 2)
        layers.append((surf, speed))

    road = opaque_surface((WIDTH, 116))
    road.fill((58, 56, 58))
    tint_noise(road, rng, (90, 24, 6), (26, 24, 24))
    add_grain(road, rng, 14)
    for _ in range(8):
        x = rng.randint(0, WIDTH)
        pygame.draw.aalines(road, (36, 34, 36), False, [(x + k * 7, 20 + math.sin(k) * 10 + k * 4) for k in range(10)])
    pygame.draw.rect(road, (232, 228, 214), (0, 6, WIDTH, 3))
    pygame.draw.rect(road, (232, 228, 214), (0, road.get_height() - 9, WIDTH, 3))

    ground = opaque_surface((WIDTH, HEIGHT - 544))
    ground.fill((206, 170, 118))
    tint_noise(ground, rng, (160, 50, 14), (40, 32, 22))
    add_grain(ground, rng, 14)
    for _ in range(220):
        p = V(rng.uniform(0, WIDTH), rng.uniform(0, ground.get_height()))
        aa_circle(ground, mix((120, 100, 80), (176, 150, 116), rng.random()), p, rng.randint(1, 3))
    for _ in range(9):
        draw_rock(ground, (rng.uniform(30, WIDTH - 30), rng.uniform(30, ground.get_height() - 20)),
                  rng.randint(10, 22), rng, (150, 126, 102))
    for _ in range(7):
        draw_shrub(ground, (rng.uniform(30, WIDTH - 30), rng.uniform(40, ground.get_height() - 20)),
                   rng.randint(16, 26), rng)
    return sky, layers, road, ground


# ------------------------------------------------------------------ snakes ---
def seg_count(length):
    return max(14, min(40, int(length / 4)))


def body_profile(u):
    """Body half-width along the snake (0 = neck, 1 = tail tip): slim neck, thick middle, fine tail."""
    if u < 0.3:
        return 0.72 + 0.28 * smoothstep(0.0, 0.3, u)
    return max(0.08, 1 - 0.92 * ((u - 0.3) / 0.7) ** 1.6)


class Trail:
    """The path the head has travelled. The body is laid along it, so it follows the head like a real snake."""
    STEP = 3.0

    def __init__(self, head, heading, length):
        self.length = length
        self.pts = []
        self.reset(head, heading)

    def reset(self, head, heading):
        d = V(math.cos(heading), math.sin(heading))
        perp = V(-d.y, d.x)
        amp = self.length * 0.1
        self.pts = []
        dist = self.length + 24
        while dist > 0:
            u = dist / self.length
            self.pts.append(V(head) - d * dist + perp * (math.sin(u * math.tau * 0.85) * amp * min(1.0, u * 3)))
            dist -= self.STEP
        self.pts.append(V(head))

    def push(self, head):
        if head.distance_squared_to(self.pts[-1]) >= self.STEP * self.STEP:
            self.pts.append(V(head))
            if len(self.pts) > 400:
                del self.pts[:100]

    def spine(self, head, n):
        spacing = self.length / (n - 1)
        out = [V(head)]
        prev = V(head)
        left = spacing
        for i in range(len(self.pts) - 1, -1, -1):
            p = self.pts[i]
            seg = prev.distance_to(p)
            while seg >= left and len(out) < n:
                prev = prev.lerp(p, left / seg)
                out.append(V(prev))
                seg -= left
                left = spacing
            if len(out) >= n:
                del self.pts[:max(0, i - 2)]
                break
            left -= seg
            prev = p
        while len(out) < n:
            d = out[-1] - out[-2] if len(out) > 1 else V(-1, 0)
            if d.length_squared() < 1e-6:
                d = V(-1, 0)
            out.append(out[-1] + d.normalize() * spacing)
        return out


def wave_spine(head, heading, length, n, t, amp, freq=6.0, k=0.7):
    d = V(math.cos(heading), math.sin(heading))
    perp = V(-d.y, d.x)
    return [head - d * (length * i / (n - 1)) + perp * (math.sin(t * freq - i * k) * amp * (i / (n - 1)))
            for i in range(n)]


def coil_spine(center, a0, length, n, r0, t):
    pts, ang = [], a0
    step = length / (n - 1)
    breathe = 1 + 0.025 * math.sin(t * 1.6)
    for i in range(n):
        r = r0 * (1 - 0.4 * i / (n - 1)) * breathe
        pts.append(center + V(math.cos(ang), math.sin(ang)) * r)
        ang -= step / r
    return pts


def ribbon(surf, color, spine, normals, halfs, scale=1.0, off=(0, 0), aa=True):
    """Tapered band along the spine, drawn as quads + joint discs so tight bends never leave holes."""
    off = V(off)
    n = len(spine)
    L = [spine[i] + normals[i] * (halfs[i] * scale) + off for i in range(n)]
    R = [spine[i] - normals[i] * (halfs[i] * scale) + off for i in range(n)]
    for i in range(n - 1):
        pygame.draw.polygon(surf, color, (L[i], L[i + 1], R[i + 1], R[i]))
        rad = halfs[i] * scale
        if rad >= 1:
            pygame.draw.circle(surf, color, spine[i] + off, rad)
    if aa and len(color) == 3:
        gfx.aapolygon(surf, ipts(L + R[::-1]), color)


VIPER_HEAD = [(1.0, 0.0), (0.84, 0.3), (0.5, 0.58), (0.08, 0.66), (-0.3, 0.52), (-0.56, 0.34)]
RACER_HEAD = [(1.08, 0.0), (0.88, 0.24), (0.46, 0.4), (0.0, 0.44), (-0.36, 0.37), (-0.6, 0.3)]


def head_poly(c, f, w, shape, scale=1.0):
    r = V(-f.y, f.x)
    half = [(x * w * scale, y * w * scale) for x, y in shape]
    return [c + f * x + r * y for x, y in half] + [c + f * x - r * y for x, y in reversed(half)]


class SnakePose:
    """A snake's body in screen space for one frame; knows how to draw its shadow and itself."""

    def __init__(self, spine, width):
        self.spine, self.width = spine, width
        n = len(spine)
        self.normals, self.halfs = [], []
        for i in range(n):
            d = spine[max(0, i - 1)] - spine[min(n - 1, i + 1)]
            if d.length_squared() < 1e-6:
                d = V(1, 0)
            d = d.normalize()
            self.normals.append(V(-d.y, d.x))
            self.halfs.append(width * 0.5 * body_profile(i / (n - 1)))
        d = spine[0] - spine[1]
        self.f = d.normalize() if d.length_squared() > 1e-6 else V(1, 0)

    @property
    def head(self):
        return self.spine[0] + self.f * (self.width * 0.12)

    def shadow(self, layer, lift=1.0):
        off = SHADOW_DIR * max(3.0, self.width * 0.3) * lift
        col = (0, 0, 0, SHADOW_ALPHA)
        ribbon(layer, col, self.spine, self.normals, self.halfs, 1.0, off, aa=False)
        pygame.draw.polygon(layer, col, [p + off for p in head_poly(self.head, self.f, self.width, VIPER_HEAD)])

    def draw(self, surf, look, t, flash=0.0, tongue=False, hood=False):
        sp, nm, hf, w = self.spine, self.normals, self.halfs, self.width
        base = mix(look["color"], (255, 255, 255), flash) if flash else look["color"]
        dark = shade(base, 0.5)
        ribbon(surf, dark, sp, nm, hf, 1.0)
        ribbon(surf, base, sp, nm, hf, 0.8, aa=False)
        self.draw_pattern(surf, look, base)
        k = len(sp) - 3
        ribbon(surf, mix(base, (255, 255, 255), 0.25 if w < 20 else 0.12), sp[:k], nm[:k], hf[:k],
               0.2 if w < 20 else 0.12, off=LIGHT_DIR * (w * 0.14), aa=False)
        if look.get("rattle"):        # rattlesnake: a few dry keratin segments on the tail tip
            d = sp[-1] - sp[-2]
            if d.length_squared() > 1e-6:
                d = d.normalize()
                for k in range(3):
                    aa_poly(surf, (206, 186, 146), oriented_ellipse(sp[-1] + d * (k * 3), d, 2.2, max(2, w * 0.18), 8))
        if look.get("collar"):        # grass snake: pale yellow collar behind the head
            for s in (-1, 1):
                aa_poly(surf, look["accent"], oriented_ellipse(sp[1] + nm[1] * (hf[1] * 0.55 * s), self.f,
                                                               w * 0.16, w * 0.2, 8))
        if hood and look.get("hood"):     # cobra spreads its hood when it strikes
            neck = self.spine[min(2, len(self.spine) - 1)]
            aa_poly(surf, dark, oriented_ellipse(neck, self.f, w * 0.9, w * 1.25, 18))
            aa_poly(surf, base, oriented_ellipse(neck, self.f, w * 0.75, w * 1.05, 18))
            aa_poly(surf, look["accent"], oriented_ellipse(neck - self.f * (w * 0.2), self.f, w * 0.2, w * 0.5, 12))
        self.draw_head(surf, look, base, dark, t, tongue)

    def draw_pattern(self, surf, look, base):
        sp, nm, hf, w = self.spine, self.normals, self.halfs, self.width
        n = len(sp)
        pat, acc = look["pattern"], look["accent"]
        if look["kind"] == "plain":
            return
        if look["kind"] == "bands":
            cols = look["bands"]
            L = [sp[i] + nm[i] * (hf[i] * 0.82) for i in range(n)]
            R = [sp[i] - nm[i] * (hf[i] * 0.82) for i in range(n)]
            for i in range(1, n - 1):
                pygame.draw.polygon(surf, cols[(i // 2) % len(cols)], (L[i], L[i + 1], R[i + 1], R[i]))
            return
        if look["kind"] == "racer":
            for side in (-1, 1):
                pts = [sp[i] + nm[i] * (hf[i] * 0.48 * side) for i in range(1, n - 2)]
                pygame.draw.lines(surf, pat, False, pts, max(1, int(w * 0.16)))
            pygame.draw.lines(surf, acc, False, sp[1:n - 3], max(1, int(w * 0.09)))
            return
        spacing = sp[0].distance_to(sp[1]) or 1
        step = max(1, round(w * 0.8 / spacing))
        for j, i in enumerate(range(2, n - 3, step)):
            d = sp[i - 1] - sp[i + 1]
            if d.length_squared() < 1e-6:
                continue
            h = hf[i]
            aa_poly(surf, pat, oriented_ellipse(sp[i], d.normalize(), h * 0.42, h * 0.62, 12))
            side = 1 if j % 2 else -1
            aa_circle(surf, shade(pat, 0.9), sp[i + 1] + nm[i + 1] * (h * 0.7 * side), max(1, h * 0.17))
        if look.get("zigzag"):
            for side in (-1, 1):
                pts = [sp[i] + nm[i] * (hf[i] * (0.56 if i % 2 else 0.8) * side) for i in range(1, n - 3)]
                pygame.draw.aalines(surf, acc, False, pts)

    def draw_head(self, surf, look, base, dark, t, tongue):
        f, w = self.f, self.width
        r = V(-f.y, f.x)
        c = self.head
        viper = look.get("head", "viper" if look["kind"] == "viper" else "racer") == "viper"
        shape = VIPER_HEAD if viper else RACER_HEAD
        if look.get("head_color"):
            base, dark = look["head_color"], shade(look["head_color"], 0.6)
        if tongue:
            tip = c + f * (w * (1.0 if viper else 1.08))
            ext = w * (0.45 + 0.25 * math.sin(t * 40))
            mid = tip + f * ext
            col = (168, 32, 48)
            lw = 2 if w >= 20 else 1
            pygame.draw.line(surf, col, tip, mid, lw)
            for s in (-1, 1):
                pygame.draw.line(surf, col, mid, mid + f * (w * 0.22) + r * (w * 0.14 * s), lw)
        aa_poly(surf, dark, head_poly(c, f, w, shape))
        aa_poly(surf, base, head_poly(c + f * (w * 0.03), f, w, shape, 0.84))
        pat = look["pattern"]
        if viper:
            aa_poly(surf, pat, oriented_ellipse(c - f * (w * 0.12), f, w * 0.24, w * 0.17, 10))
            for s in (-1, 1):
                capsule(surf, pat, c + f * (w * 0.32) + r * (w * 0.4 * s), c - f * (w * 0.44) + r * (w * 0.4 * s),
                        max(1.5, w * 0.1))
        else:
            for s in (-1, 1):
                capsule(surf, pat, c + f * (w * 0.78) + r * (w * 0.16 * s), c - f * (w * 0.5) + r * (w * 0.3 * s),
                        max(1.5, w * 0.09))
        aa_poly(surf, mix(base, (255, 255, 255), 0.22),
                oriented_ellipse(c + f * (w * 0.2) + LIGHT_DIR * (w * 0.06), f, w * 0.3, w * 0.14, 10))
        ex, ey = (0.38, 0.47) if viper else (0.46, 0.33)
        for s in (-1, 1):
            e = c + f * (w * ex) + r * (w * ey * s)
            if look.get("horns"):
                horn = [e + f * (w * 0.1), e - f * (w * 0.08), e + r * (w * 0.36 * s) - f * (w * 0.02)]
                aa_poly(surf, shade(base, 0.62), [p + V(1, 1) for p in horn])
                aa_poly(surf, shade(base, 1.12), horn)
            aa_circle(surf, (186, 150, 70) if w >= 20 else (24, 20, 16), e, max(1.6, w * 0.12))
            if w >= 20:
                aa_poly(surf, (12, 10, 8), oriented_ellipse(e, f, w * 0.1, w * 0.03, 8))
            if w >= 20:
                aa_circle(surf, (255, 255, 255), e + LIGHT_DIR * (w * 0.04), w * 0.03)


def draw_eggs(surf, c, seed):
    rng = random.Random(seed)
    blit_center(surf, soft_blob(64, 46, 90), V(c) + (2, 3))
    eggs = [(V(c) + V(rng.uniform(-11, 11), rng.uniform(-8, 8)), rng.uniform(0, 360)) for _ in range(5)]
    for p, ang in sorted(eggs, key=lambda e: e[0].y):
        f = V(1, 0).rotate(ang)
        aa_poly(surf, (176, 164, 136), oriented_ellipse(p + (1.5, 1.5), f, 7, 5))
        aa_poly(surf, (236, 228, 206), oriented_ellipse(p, f, 6.6, 4.6))
        aa_poly(surf, (250, 246, 232), oriented_ellipse(p + LIGHT_DIR * 1.6, f, 3.4, 2.2))


# ----------------------------------------------------------------- entities ---
class Player:
    def __init__(self, x, y):
        self.pos = V(x, y)
        self.hp = PLAYER_START_HP
        self.points = 0
        self.inventory = set()
        self.held = None
        self.facing = V(1, 0)
        self.attack_cd = 0.0
        self.swing = 0.0
        self.hurt_flash = 0.0
        self.caught = []            # names of every snake bagged
        self.caught_species = []    # species still in the bag (can become a pet, or food for snake-eaters)
        self.animals = []           # small animals bagged
        self.food = {}              # food type -> count, for feeding the pet
        self.stuck = 0.0            # seconds left caught in a trap
        self.medkit_uses = 0        # first-aid kit charges (F)
        self.antivenom = 0          # antivenom doses (V)
        self.poison = 0.0           # seconds of venom poisoning left
        self.poison_dps = 0.0
        self.poison_kind = None     # "mild" / "hemo" / "neuro"
        self.constrict = 0.0        # seconds a constrictor is still squeezing your arm
        self.constrict_taps = 0
        self.constrict_color = (120, 90, 60)
        self.shout, self.shout_t = "", 0.0      # what the character yells after a bite
        # animation only
        self.walk = 0.0
        self.moving = 0.0
        self.stride = 0.0
        self.move_dir = V(1, 0)

    def move(self, dt, bounds, circles=(), rects=(), radius=None):
        keys = pygame.key.get_pressed()
        v = V(key_held(keys, pygame.K_d, pygame.KSCAN_D) - key_held(keys, pygame.K_a, pygame.KSCAN_A),
              key_held(keys, pygame.K_s, pygame.KSCAN_S) - key_held(keys, pygame.K_w, pygame.KSCAN_W))
        if self.stuck > 0:
            self.stuck = max(0.0, self.stuck - dt)
            v = V()
        if self.constrict > 0:                    # arm wrapped by a constrictor: can't walk, being squeezed
            self.constrict = max(0.0, self.constrict - dt)
            self.hp -= CONSTRICT_DPS * dt
            v = V()
        if v.length_squared():
            v = v.normalize()
        speed = PLAYER_SPEED
        if self.poison > 0 and self.poison_kind == "hemo":
            speed *= 0.6                          # swollen, painful leg/arm: limping
        elif self.poison > 0 and self.poison_kind == "neuro":
            speed *= 0.8
            v = v.rotate(math.sin(pygame.time.get_ticks() * 0.004) * 25)     # staggering
        old = V(self.pos)
        self.pos += v * speed * dt
        push_out(self.pos, radius or PLAYER_RADIUS, circles, rects)
        self.pos.x = max(bounds.left + 15, min(bounds.right - 15, self.pos.x))
        self.pos.y = max(bounds.top + 15, min(bounds.bottom - 15, self.pos.y))
        self.attack_cd = max(0, self.attack_cd - dt)
        self.swing = max(0, self.swing - dt)
        self.hurt_flash = max(0, self.hurt_flash - dt)
        if self.poison > 0:                       # venom keeps working until treated or worn off
            self.hp -= self.poison_dps * dt
            self.poison = max(0.0, self.poison - dt)
            if self.poison == 0:
                self.poison_kind = None
        self.shout_t = max(0.0, self.shout_t - dt)
        moved = self.pos.distance_to(old)
        if moved > 0.1:
            self.walk += moved * 0.12
            self.moving = min(1.0, self.moving + dt * 8)
            self.move_dir = (self.pos - old).normalize()
        else:
            self.moving = max(0.0, self.moving - dt * 8)
        self.stride += moved

    def aim_at(self, screen_pos, mouse):
        v = V(mouse) - screen_pos
        if v.length_squared() > 4:
            self.facing = v.normalize()

    def hurt(self, amount):
        self.hp -= amount
        self.hurt_flash = 0.35

    def poison_by(self, venom, kind="hemo"):
        """Venomous bite: poisoning that drains HP over time - stronger venom drains faster.
        Neurotoxic venom acts faster; a worse poisoning replaces a milder one."""
        if kind == "mild":
            if self.poison_kind in ("hemo", "neuro"):
                return
            self.poison, self.poison_dps, self.poison_kind = max(self.poison, MILD_SECS), MILD_DPS, "mild"
            return
        rate = POISON_DPS * venom / 25 * (1.4 if kind == "neuro" else 1.0)
        self.poison = max(self.poison, POISON_MIN_SECS + venom * 0.2)
        self.poison_dps = max(self.poison_dps if self.poison_kind in ("hemo", "neuro") else 0, rate)
        if self.poison_kind != "neuro":
            self.poison_kind = kind

    def yell(self, text):
        self.shout, self.shout_t = text, 1.8

    def draw(self, surf, sp, light=False, scale=1.0):
        draw_person(surf, sp, self.facing, self.walk, self.moving, hook="hook" in self.inventory, light=light,
                    scale=scale,
                    swing=self.swing, hurt=self.hurt_flash, poison=self.poison, poison_kind=self.poison_kind,
                    constrict=self.constrict_color if self.constrict > 0 else None)


PERSON_HAND_Y = 26      # flashlight / hook height above the feet, for the light cone origin


def draw_person(surf, sp, f, walk=0.0, moving=0.0, shirt=(156, 142, 100), hat=(182, 156, 104),
                pack=(66, 74, 46), hook=False, light=False, swing=0.0, hurt=0.0, cap=False, poison=0.0,
                poison_kind=None, constrict=None, scale=1.0, hair=(74, 52, 36), bun=False, glasses=False,
                coat=None):
    """3/4-view person standing at sp (= feet): legs, boots, shirt, backpack, arms, a face, and a
    wide-brim hat (or a cap). The body turns to the nearest of 4 directions; the arms aim exactly at f.
    scale enlarges the whole figure (used indoors, where the camera is closer).
    Character options: hat=None (bare head showing the hair), bun (hair tied up), glasses,
    coat (long open coat over the shirt), pack=None (no backpack)."""
    k = scale
    sp, f = V(sp), V(f)
    if f.length_squared() < 1e-6:
        f = V(0, 1)
    f = f.normalize()
    side = abs(f.x) > abs(f.y) * 1.1
    facing = ("right" if f.x > 0 else "left") if side else ("down" if f.y > 0 else "up")
    sx = 1 if f.x >= 0 else -1                         # which way a side view looks
    pants, boot = (92, 82, 62), (46, 36, 28)
    skin, skin_dark = SKIN, shade(SKIN, 0.82)
    shirt_dark = shade(shirt, 0.72)
    sleeve = shade(coat, 0.8) if coat else shirt_dark
    bob = abs(math.sin(walk)) * 1.5 * moving

    def O(x, y):                                        # offset from the feet, scaled
        return sp + V(x, y) * k

    def E(c, d, a, b, n=16):                            # scaled oriented ellipse
        return oriented_ellipse(c, d, a * k, b * k, n)

    def line(col, p, q, w):
        pygame.draw.line(surf, col, p, q, max(1, round(w * k)))

    hip, chest, head = O(0, -16 - bob), O(0, -27 - bob), O(0, -42 - bob)
    shoulder_y = -33 - bob

    blit_center(surf, soft_blob(int(30 * k), int(12 * k), 130), O(2, 1))

    def legs():
        for kk, ph in ((-1, 0.0), (1, math.pi)):
            swing_ = math.sin(walk + ph) * moving
            if side:
                foot = O(swing_ * 7 * sx, -max(0, -math.cos(walk + ph)) * 3 * moving)
                top = hip + V(kk * 1.5, 0) * k
                col = shade(pants, 0.8) if kk == -1 else pants
            else:
                foot = O(kk * 5, -max(0, swing_) * 3)
                top = hip + V(kk * 4, 0) * k
                col = pants
            capsule(surf, shade(col, 0.75), top, foot + V(0, -3) * k, 7 * k)
            capsule(surf, col, top + V(-0.8, 0) * k, foot + V(-0.8, -3) * k, 5 * k)
            boot_f = V(sx, 0) if side else V(0, 1 if facing == "down" else -1)
            aa_poly(surf, boot, E(foot + boot_f * ((2 if side else 0) * k), V(1, 0), 5.5 if not side else 6.5, 3, 12))
            if k > 1.3:                                  # close up: laces + sole edge
                pygame.draw.aaline(surf, (150, 130, 100), foot + V(-2, -2) * k, foot + V(2, -2) * k)

    def backpack(front):
        if pack is None:
            return
        if facing == "up" and front:
            r = pygame.Rect(0, 0, 18 * k, 20 * k)
            r.center = (chest.x, chest.y + 1 * k)
            pygame.draw.rect(surf, shade(pack, 0.7), r.inflate(2 * k, 2 * k), border_radius=int(5 * k))
            pygame.draw.rect(surf, pack, r, border_radius=int(5 * k))
            pygame.draw.rect(surf, shade(pack, 1.3), (r.left + 3 * k, r.top + 3 * k, r.w - 6 * k, 6 * k),
                             border_radius=int(3 * k))
            line(shade(pack, 0.6), (r.left + 2 * k, r.centery + 3 * k), (r.right - 2 * k, r.centery + 3 * k), 1)
        elif side and not front:
            c = chest + V(-sx * 8, 1) * k
            aa_poly(surf, shade(pack, 0.7), E(c, V(0, 1), 11, 6.5, 14))
            aa_poly(surf, pack, E(c + V(-sx * 0.5, -1) * k, V(0, 1), 9.5, 5, 14))

    def torso():
        w = 7.5 if side else 10
        if coat:                                 # long open coat reaching mid-thigh, shirt showing in front
            coat_dark = shade(coat, 0.7)
            aa_poly(surf, coat_dark, E(chest + V(0, 5) * k, V(0, 1), 17, w + 2.5, 18))
            aa_poly(surf, coat, E(chest + V(-0.6, 4) * k, V(0, 1), 15.8, w + 1.2, 18))
            if facing == "down":
                aa_poly(surf, shirt, E(chest + V(0, -3) * k, V(0, 1), 9, 3.6, 14))
                for kk in (-1, 1):               # lapels and patch pockets
                    pygame.draw.aaline(surf, coat_dark, chest + V(kk * 1.5, -11) * k, chest + V(kk * 4.5, 8) * k)
                    pygame.draw.aaline(surf, coat_dark, chest + V(kk * 4.5, 8) * k, chest + V(kk * 1, 18) * k)
                    pocket = pygame.Rect(0, 0, 5 * k, 4.5 * k)
                    pocket.center = (chest.x + kk * 7 * k, chest.y + 10 * k)
                    pygame.draw.rect(surf, coat_dark, pocket, 1, border_radius=max(1, int(k)))
                if k > 1.3:                      # pen in the breast pocket
                    line((40, 70, 140), chest + V(-6.5, -6) * k, chest + V(-6.5, -2) * k, 1.2)
            elif side:
                pygame.draw.aaline(surf, coat_dark, chest + V(sx * 4, -10) * k, chest + V(sx * 5, 17) * k)
            return
        aa_poly(surf, shirt_dark, E(chest, V(0, 1), 12, w + 1.5, 18))
        aa_poly(surf, shirt, E(chest + V(-1 if not side else -sx * 0.5, -1) * k, V(0, 1), 10.5, w, 18))
        line((70, 52, 36), (chest.x - w * k, hip.y - 2 * k), (chest.x + w * k, hip.y - 2 * k), 3)      # belt
        if facing == "down":                     # backpack straps + shirt placket + pocket
            for kk in (-1, 1) if pack is not None else ():
                line(shade(pack, 0.9), chest + V(kk * 6, -10) * k, chest + V(kk * 5, 6) * k, 2)
            pygame.draw.aaline(surf, shirt_dark, chest + V(0, -8) * k, chest + V(0, 9) * k)
            if k > 1.3:
                pygame.draw.rect(surf, shirt_dark, (chest.x + 2 * k, chest.y - 6 * k, 4 * k, 4 * k), 1)

    tool_dir = V(f)
    if swing > 0:
        tool_dir = f.rotate((swing / 0.15 - 0.5) * 110)

    def arms():
        for kk in (-1, 1):
            if side:
                shoulder = V(chest.x + sx * (2 if kk == 1 else -1) * k, sp.y + shoulder_y * k)
            else:
                shoulder = V(chest.x + kk * 10 * k, sp.y + shoulder_y * k)
            holds_hook = hook and kk == 1
            holds_light = light and kk == -1
            if holds_hook or holds_light:
                d = tool_dir if holds_hook else f
                hand = shoulder + V(d.x * 13, d.y * 9 + 6) * k
            else:
                hand = shoulder + V(math.sin(walk + (0 if kk == 1 else math.pi)) * 5 * moving * (sx if side else 0.4),
                                    13) * k
            elbow = shoulder.lerp(hand, 0.5) + V(kk * 2 if not side else 0, 1) * k
            capsule(surf, sleeve, shoulder, elbow, 6 * k)
            capsule(surf, skin_dark, elbow, hand, 4.5 * k)
            if holds_hook:
                rt = V(-tool_dir.y, tool_dir.x)
                grip = hand - tool_dir * 6 * k
                tip = hand + (tool_dir * 40 + rt * 3) * k
                capsule(surf, (50, 50, 54), grip, tip, 4 * k)
                capsule(surf, (176, 178, 184), grip + LIGHT_DIR * 0.6 * k, tip + LIGHT_DIR * 0.6 * k, 2 * k)
                capsule(surf, (24, 24, 26), grip - tool_dir * 2 * k, hand + tool_dir * 6 * k, 6 * k)
                dd = (tip - grip).normalize()
                pd = V(-dd.y, dd.x)
                center, v0 = tip + pd * 5 * k, -pd * 5 * k
                sgn = 1 if v0.rotate(90).dot(dd) > 0 else -1
                pts = [center + v0.rotate(sgn * j * 22) for j in range(9)]
                for a, b in zip(pts, pts[1:]):
                    capsule(surf, (150, 152, 158), a, b, 3 * k)
            if holds_light:
                capsule(surf, (36, 36, 40), hand - f * 2 * k, hand + f * 10 * k, 6 * k)
                aa_circle(surf, (255, 244, 210), hand + f * 11 * k, 3 * k)
            aa_circle(surf, skin, hand, 3.2 * k)

    def head_and_hat():
        aa_circle(surf, skin_dark, head, 8.5 * k)
        aa_circle(surf, skin, head + V(-0.5, -0.5) * k, 7.8 * k)
        hair_dark = shade(hair, 0.75)
        if hat is None:                          # bare head: the hair itself is visible
            if facing == "up":
                aa_poly(surf, hair_dark, E(head, V(0, 1), 8.6, 8.6, 18))
                aa_poly(surf, hair, E(head + V(-0.4, -0.6) * k, V(0, 1), 7.9, 7.9, 18))
            elif facing == "down":
                for kk in (-1, 1):               # locks framing the face
                    aa_poly(surf, hair_dark, E(head + V(kk * 7.2, -0.5) * k, V(0, 1), 4.6, 2.2, 12))
                aa_poly(surf, hair_dark, E(head + V(0, -5) * k, V(1, 0), 8.8, 4.4, 18))
                aa_poly(surf, hair, E(head + V(-0.4, -5.6) * k, V(1, 0), 8.2, 3.8, 18))
                pygame.draw.aaline(surf, hair_dark, head + V(1, -9) * k, head + V(-2, -2.6) * k)   # side parting
            else:
                aa_poly(surf, hair_dark, E(head + V(-sx * 1.2, -4.2) * k, V(1, 0), 8.6, 4.6, 16))
                aa_poly(surf, hair, E(head + V(-sx * 1.5, -4.8) * k, V(1, 0), 7.8, 3.8, 16))
        if facing == "up":
            aa_poly(surf, hair, E(head + V(0, 1) * k, V(0, 1), 7, 7.5, 14))
        elif facing == "down":
            for kk in (-1, 1):
                aa_circle(surf, (30, 24, 20), head + V(kk * 3, 0.5) * k, 1.4 * k)
                aa_circle(surf, (255, 255, 255), head + V(kk * 3 - 0.4, 0) * k, 0.5 * k)
                if k > 1.3:                               # eyebrows
                    pygame.draw.aaline(surf, (90, 64, 44), head + V(kk * 4.5, -2.2) * k, head + V(kk * 1.6, -2.6) * k)
            aa_circle(surf, skin_dark, head + V(0, 3) * k, 1.2 * k)
            pygame.draw.aaline(surf, (150, 80, 70), head + V(-2, 5.3) * k, head + V(2, 5.3) * k)
        else:
            aa_poly(surf, hair, E(head + V(-sx * 3.5, 0) * k, V(0, 1), 6.5, 4, 12))
            aa_circle(surf, (30, 24, 20), head + V(sx * 3.5, 0) * k, 1.4 * k)
            aa_circle(surf, skin, head + V(sx * 7.6, 2) * k, 2 * k)                  # nose in profile
            aa_circle(surf, skin_dark, head + V(-sx * 1, 1) * k, 1.8 * k)            # ear
        if glasses and facing != "up":
            frame = (40, 34, 30)
            if facing == "down":
                for kk in (-1, 1):                # thin round frames, eyes visible through them
                    gfx.aacircle(surf, int(head.x + kk * 3.2 * k), int(head.y + 0.5 * k), max(2, int(3 * k)), frame)
                pygame.draw.aaline(surf, frame, head + V(-0.2, 0.2) * k, head + V(0.2, 0.2) * k)
            else:
                lens = head + V(sx * 4, 0.3) * k
                gfx.aacircle(surf, int(lens.x), int(lens.y), max(2, int(2.6 * k)), frame)
                line(frame, lens - V(sx * 2.6, 0) * k, head + V(-sx * 1, 0) * k, 0.8)      # arm to the ear
        if hat is None:
            if bun:                              # hair tied up in a bun on the crown
                b = head + (V(0, -8.5) if not side else V(-sx * 5.5, -7)) * k
                aa_circle(surf, hair_dark, b, 4.4 * k)
                aa_circle(surf, hair, b + V(-0.5, -0.5) * k, 3.7 * k)
                aa_circle(surf, shade(hair, 1.12), b + V(-1.3, -1.4) * k, 1.4 * k)
        elif cap:
            dome = head + V(0, -4) * k
            aa_poly(surf, shade(hat, 0.65), E(dome, V(1, 0), 9, 5.5, 16))
            aa_poly(surf, hat, E(dome + V(-0.5, -1) * k, V(1, 0), 8.5, 4.5, 16))
            aa_circle(surf, shade(hat, 1.3), dome + V(-2, -2) * k, 1.8 * k)
            if facing == "down":
                aa_poly(surf, shade(hat, 0.75), E(head + V(0, -1) * k, V(1, 0), 7, 2.4, 12))
            elif side:
                aa_poly(surf, shade(hat, 0.75), E(dome + V(sx * 9, 2.5) * k, V(1, 0), 6, 2.2, 12))
        else:
            brim = head + V(0, -4) * k
            aa_poly(surf, shade(hat, 0.6), E(brim + V(0, 1) * k, V(1, 0), 15, 5.5, 20))
            aa_poly(surf, hat, E(brim, V(1, 0), 14.5, 4.8, 20))
            crown = head + V(0, -8) * k
            aa_poly(surf, shade(hat, 0.85), E(crown, V(1, 0), 8, 5.5, 16))
            line((94, 70, 44), crown + V(-7.5, 3) * k, crown + V(7.5, 3) * k, 2)
            aa_poly(surf, shade(hat, 1.1), E(crown + V(-2, -2) * k, V(1, 0), 4, 2, 10))

    if swing > 0:
        mid = O(0, -PERSON_HAND_Y)
        ring = [mid + f.rotate(a) * 70 * k for a in range(-55, 56, 10)]
        ring += [mid + f.rotate(a) * 26 * k for a in range(55, -56, -10)]
        aa_poly(surf, (255, 255, 240, int(90 * swing / 0.15)), ring, aa=False)
    if facing == "up":                   # arms + tools are in front of the body, away from us
        arms()
    backpack(front=False)
    legs()
    torso()
    backpack(front=True)
    head_and_hat()
    if facing != "up":
        arms()
    ticks = pygame.time.get_ticks()
    if constrict:                         # snake coils wrapped round the arm and chest
        for kk in range(3):
            y = chest.y + (-6 + kk * 7) * k
            aa_poly(surf, shade(constrict, 0.6), E(V(chest.x, y + k), V(1, 0), 14, 3.6, 16))
            aa_poly(surf, constrict, E(V(chest.x, y), V(1, 0), 13, 2.8, 16))
    if poison > 0:
        col = {"hemo": (220, 60, 50), "neuro": (150, 90, 230), "mild": (230, 200, 80)}.get(poison_kind, (90, 220, 80))
        a = int(60 + 45 * math.sin(ticks * 0.008))
        aa_poly(surf, (*col, a), E(chest + V(0, -4) * k, V(0, 1), 22, 13, 18), aa=False)
        if poison_kind == "neuro":        # dizzy: little stars circling the head
            for kk in range(3):
                a2 = ticks * 0.006 + kk * math.tau / 3
                aa_circle(surf, (200, 180, 255), head + V(math.cos(a2) * 13, -14 + math.sin(a2) * 4) * k, 2 * k)
    if hurt > 0:
        aa_poly(surf, (255, 40, 30, int(150 * hurt / 0.35)), E(chest + V(0, -4) * k, V(0, 1), 24, 14, 18), aa=False)


PLANE_ACCENT, PLANE_GOLD = (24, 76, 150), (232, 172, 42)


def _ss_surface(w, h, fill):
    """Transparent canvas whose clear colour matches the subject, so smooth-scaling never leaves dark fringes."""
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    s.fill((*fill, 0))
    return s


@lru_cache(maxsize=16)
def airliner_sprite(length, gear=False):
    """Side view of a twin-engine airliner, nose right. Drawn 3x larger with plain polygons, then
    smooth-scaled down - that gives clean anti-aliased edges and soft gradients. Returns (surface, anchor)."""
    SS = 3
    k = length * SS / 320
    W, H = int(length * SS * 1.12), int(length * SS * 0.62)
    o = V(W * 0.52, H * 0.5)

    def P(x, y):
        return (o.x + x * k, o.y + y * k)

    def poly(surf, col, pts):
        pygame.draw.polygon(surf, col, [P(*p) for p in pts])

    def ell(surf, col, x, y, w, h):
        pygame.draw.ellipse(surf, col, pygame.Rect(P(x, y), (w * k, h * k)))

    s = _ss_surface(W, H, (206, 210, 218))
    poly(s, (140, 146, 160), [(-38, -15), (-30, -15), (-40, -27), (-46, -27)])        # far winglet tip peeking over
    poly(s, PLANE_ACCENT, [(-118, -15), (-152, -82), (-128, -84), (-92, -16)])        # tail fin
    poly(s, shade(PLANE_ACCENT, 1.3), [(-112, -16), (-142, -76), (-134, -77), (-104, -16)])
    logo = [P(-122 + math.sin(j * 0.32) * 5 - j * 0.55, -24 - j * 1.75) for j in range(30)]     # gold snake logo
    pygame.draw.lines(s, PLANE_GOLD, False, logo, max(2, int(2.6 * k)))
    pygame.draw.circle(s, PLANE_GOLD, logo[-1], 2.4 * k)
    poly(s, (160, 166, 178), [(-142, -8), (-122, -8), (-156, -22), (-168, -22)])      # far stabiliser

    nose = [i * math.pi / 2 / 14 for i in range(15)]
    top = [(-166, -11), (-152, -14), (-136, -16.5)] + [(x, -17) for x in range(-120, 111, 10)] + \
          [(110 + 50 * math.sin(a), -17 * math.cos(a) + 3 * math.sin(a)) for a in nose[1:]]
    bottom = [(110 + 50 * math.sin(a), 17 * math.cos(a) + 3 * math.sin(a)) for a in reversed(nose)] + \
             [(x, 17) for x in range(100, -111, -10)] + [(-110 - 56 * t, 17 - 26 * t ** 1.3) for t in
                                                          [i / 8 for i in range(1, 9)]]
    body = top + bottom
    paint = pygame.Surface((W, H), pygame.SRCALPHA)
    y0, y1 = o.y - 17 * k, o.y + 17 * k
    for y in range(H):                                                                  # rounded-cylinder shading
        t = clamp((y - y0) / (y1 - y0), 0, 1)
        col = mix((255, 255, 255), (244, 246, 250), t / 0.3) if t < 0.3 else \
            mix((244, 246, 250), (214, 218, 228), (t - 0.3) / 0.4) if t < 0.7 else \
            mix((214, 218, 228), (164, 170, 184), (t - 0.7) / 0.3)
        paint.fill((*col, 255), (0, y, W, 1))
    pygame.draw.polygon(paint, PLANE_ACCENT, [P(-160, 3), P(150, 3), P(152, 7), P(-160, 7)])      # cheatline
    pygame.draw.polygon(paint, PLANE_GOLD, [P(-160, 8.5), P(148, 8.5), P(148, 10), P(-160, 10)])
    for x in range(-104, 108, 8):                                                       # cabin windows
        r = pygame.Rect(P(x, -8), (3.4 * k, 5.2 * k))
        pygame.draw.rect(paint, (52, 70, 96), r, border_radius=int(1.6 * k))
        pygame.draw.rect(paint, (120, 150, 180), (r.x, r.y, r.w, max(1, r.h // 3)), border_radius=int(k))
    for x in (-116, 94):                                                                # doors
        pygame.draw.rect(paint, (170, 176, 188), pygame.Rect(P(x, -12), (8 * k, 22 * k)), max(1, int(0.7 * k)),
                         border_radius=int(2 * k))
    for x in range(-120, 120, 40):                                                      # panel lines
        pygame.draw.line(paint, (226, 228, 236), P(x, -16), P(x, 16), max(1, int(0.5 * k)))
    pygame.draw.polygon(paint, (34, 50, 74), [P(136, -12.5), P(146, -10), P(150, -5.5), P(138, -6)])   # cockpit
    pygame.draw.polygon(paint, (34, 50, 74), [P(127, -13), P(134, -13), P(136, -6), P(128, -6)])
    label = font(max(8, int(6.5 * k))).render("SNAKE AIR", True, PLANE_ACCENT)
    paint.blit(label, label.get_rect(midleft=P(-70, -12)))
    mask = pygame.Surface((W, H), pygame.SRCALPHA)
    pygame.draw.polygon(mask, (255, 255, 255, 255), [P(*p) for p in body])
    paint.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    s.blit(paint, (0, 0))
    pygame.draw.lines(s, (150, 156, 170), True, [P(*p) for p in body], max(1, int(0.6 * k)))

    poly(s, (196, 200, 210), [(-140, 0), (-118, 0), (-154, 20), (-170, 20)])          # near stabiliser
    ell(s, (204, 208, 218), -24, 8, 66, 12)                                              # wing-root fairing
    poly(s, (166, 172, 186), [(-16, 8), (46, 8), (-4, 62), (-30, 64)])                  # near wing
    poly(s, (198, 204, 214), [(-8, 8), (46, 8), (8, 38), (-14, 40)])
    pygame.draw.line(s, (138, 144, 158), P(-22, 30), P(-34, 62), max(1, int(0.7 * k)))  # flap line
    poly(s, PLANE_ACCENT, [(-4, 62), (-30, 64), (-38, 74), (-28, 74)])                  # winglet
    poly(s, (178, 184, 196), [(2, 20), (24, 20), (20, 28), (4, 28)])                    # pylon
    ell(s, (138, 144, 158), -20, 24, 52, 22)                                             # engine nacelle
    ell(s, (196, 202, 214), -16, 25, 46, 9)
    ell(s, (214, 218, 228), 26, 25, 8, 20)                                               # intake lip
    ell(s, (44, 46, 54), 28, 27.5, 5, 15)                                                # fan
    pygame.draw.circle(s, (200, 202, 210), P(30.5, 35), 1.5 * k)                         # spinner
    poly(s, (104, 108, 120), [(-19, 29), (-30, 35), (-19, 41)])                          # exhaust cone
    if gear:
        for x, wheels in ((124, (124,)), (-4, (-9, 2))):
            pygame.draw.line(s, (120, 124, 134), P(x, 14), P(x, 38), max(2, int(2.2 * k)))
            for wx in wheels:
                pygame.draw.circle(s, (32, 32, 36), P(wx, 41), 5.5 * k)
                pygame.draw.circle(s, (150, 150, 158), P(wx, 41), 2.2 * k)
    pygame.draw.circle(s, (230, 40, 40), P(-8, -18), 1.7 * k)                            # beacon
    pygame.draw.circle(s, (60, 220, 90), P(-30, 64), 1.6 * k)                            # nav light
    return pygame.transform.smoothscale(s, (W // SS, H // SS)), o / SS


def draw_airliner(surf, c, s=1.0, gear=False, angle=0.0):
    spr, anchor = airliner_sprite(int(320 * s), gear)
    if angle:
        rot = pygame.transform.rotozoom(spr, angle, 1)
        off = (anchor - V(spr.get_size()) / 2).rotate(-angle)
        blit_center(surf, rot, V(c) - off)
    else:
        surf.blit(spr, (c[0] - anchor.x, c[1] - anchor.y))


@lru_cache(maxsize=4)
def plane_top_sprite(length=56):
    """The same airliner seen from directly above, pointing right (for the flight map)."""
    SS = 4
    k = length * SS / 100
    W = H = int(length * SS * 1.05)
    o = V(W / 2, H / 2)

    def P(x, y):
        return (o.x + x * k, o.y + y * k)

    s = _ss_surface(W, H, (226, 228, 234))
    for sy in (-1, 1):
        pygame.draw.polygon(s, (186, 190, 202), [P(12, 0), P(-12, 48 * sy), P(-20, 48 * sy), P(-8, 0)])   # wing
        pygame.draw.polygon(s, (214, 218, 228), [P(12, 0), P(-6, 34 * sy), P(-10, 34 * sy), P(2, 0)])
        pygame.draw.polygon(s, PLANE_ACCENT, [P(-12, 48 * sy), P(-20, 48 * sy), P(-21, 50 * sy), P(-13, 50 * sy)])
        pygame.draw.ellipse(s, (130, 136, 150), pygame.Rect(P(-6, 17 * sy - 3), (16 * k, 6 * k)))    # engine
        pygame.draw.polygon(s, (196, 200, 210), [P(-36, 0), P(-46, 16 * sy), P(-50, 16 * sy), P(-46, 0)])
    pygame.draw.ellipse(s, (232, 234, 240), pygame.Rect(P(-50, -5.5), (100 * k, 11 * k)))       # fuselage
    pygame.draw.ellipse(s, (255, 255, 255), pygame.Rect(P(-44, -3.5), (88 * k, 4 * k)))
    pygame.draw.polygon(s, PLANE_ACCENT, [P(-50, -1.5), P(-36, -1.5), P(-36, 1.5), P(-50, 1.5)])      # fin from above
    pygame.draw.polygon(s, (40, 56, 80), [P(42, -2.5), P(46, -1.5), P(46, 1.5), P(42, 2.5)])          # cockpit
    return pygame.transform.smoothscale(s, (W // SS, H // SS))


def draw_plane_icon(surf, c, d):
    """Airliner seen from above, pointing along d, with its shadow on the map below."""
    d = V(d)
    rot = pygame.transform.rotozoom(plane_top_sprite(), -math.degrees(math.atan2(d.y, d.x)), 1)
    shadow = rot.copy()
    shadow.fill((0, 0, 0, 90), special_flags=pygame.BLEND_RGBA_MULT)
    blit_center(surf, shadow, V(c) + (10, 16))
    blit_center(surf, rot, c)


MAP_LON, MAP_LAT = (-170, 175), (80, -58)


def geo(lon, lat):
    """Longitude/latitude -> screen position on the flight map (simple equirectangular)."""
    return V((lon - MAP_LON[0]) / (MAP_LON[1] - MAP_LON[0]) * WIDTH,
             30 + (lat - MAP_LAT[0]) / (MAP_LAT[1] - MAP_LAT[0]) * (HEIGHT - 50))


CONTINENTS = {
    "na": [(-168, 66), (-140, 70), (-95, 72), (-75, 62), (-60, 52), (-66, 45), (-75, 35), (-81, 25), (-97, 18),
           (-90, 15), (-83, 9), (-78, 8), (-95, 15), (-105, 20), (-110, 23), (-117, 32), (-124, 40), (-125, 48),
           (-135, 58), (-150, 60), (-165, 60)],
    "sa": [(-80, 10), (-62, 10), (-50, 0), (-35, -7), (-40, -22), (-48, -28), (-58, -38), (-65, -55), (-72, -50),
           (-73, -35), (-71, -18), (-81, -5)],
    "eu": [(-10, 36), (-9, 43), (-2, 44), (-5, 48), (0, 50), (5, 53), (8, 57), (5, 62), (15, 69), (28, 71), (40, 66),
           (30, 60), (40, 55), (45, 45), (36, 42), (28, 41), (26, 38), (15, 40), (12, 44), (8, 44), (3, 42)],
    "af": [(-17, 21), (-10, 30), (-5, 36), (10, 37), (20, 32), (32, 31), (35, 28), (43, 12), (51, 11), (40, -5),
           (40, -15), (35, -25), (28, -34), (19, -35), (12, -18), (9, -2), (-8, 4), (-16, 12)],
    "as": [(40, 66), (60, 70), (80, 73), (105, 77), (140, 72), (170, 68), (160, 60), (142, 52), (135, 43),
           (122, 40), (121, 30), (110, 20), (106, 10), (100, 13), (98, 8), (92, 22), (80, 13), (77, 8), (72, 20),
           (66, 25), (57, 25), (52, 27), (48, 30), (43, 14), (35, 28), (36, 36), (45, 45), (40, 55), (30, 60)],
    "au": [(114, -22), (122, -18), (131, -12), (137, -12), (142, -11), (146, -19), (153, -25), (150, -37),
           (141, -38), (131, -31), (115, -34)],
    "gl": [(-55, 60), (-45, 60), (-20, 70), (-20, 80), (-60, 80), (-70, 76)],
}


def build_world_map():
    rng = random.Random(9)
    s = vertical_gradient(WIDTH, HEIGHT, [(0, (40, 92, 140)), (1, (20, 56, 102))])
    tint_noise(s, rng, (300, 90, 30), (16, 20, 24))
    grid = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    for lon in range(-150, 180, 30):
        pygame.draw.line(grid, (255, 255, 255, 26), geo(lon, MAP_LAT[0]), geo(lon, MAP_LAT[1]))
    for lat in range(-45, 80, 15):
        pygame.draw.line(grid, (255, 255, 255, 26), geo(MAP_LON[0], lat), geo(MAP_LON[1], lat))
    s.blit(grid, (0, 0))
    land = opaque_surface((WIDTH, HEIGHT))
    land.fill((206, 186, 136))
    tint_noise(land, rng, (160, 50, 14), (40, 46, 26))
    mask = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    for pts in CONTINENTS.values():
        poly = [geo(*p) for p in pts]
        aa_poly(s, (30, 70, 112), [q + V(5, 6) for q in poly])          # soft drop shadow on the sea
        pygame.draw.polygon(mask, (255, 255, 255, 255), poly)
    tex = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    tex.blit(land, (0, 0))
    tex.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    s.blit(tex, (0, 0))
    for pts in CONTINENTS.values():
        pygame.draw.aalines(s, (140, 120, 82), True, [geo(*p) for p in pts])
    return s

def draw_critter(surf, c, f, look, t, moving):
    """Rodent (gerbil / jerboa / kangaroo rat) or frog, seen from above."""
    c, f = V(c), V(f)
    r = V(-f.y, f.x)
    col = look["color"]
    hop = abs(math.sin(t * 9)) * 3 * moving if look["hop"] else 0
    blit_center(surf, soft_blob(22, 18, 100), c + SHADOW_DIR * (3 + hop))
    c = c - V(0, hop)
    if look.get("frog"):
        for s in (-1, 1):
            knee = c - f * 3 + r * (9 * s)
            capsule(surf, shade(col, 0.7), c - f * 2 + r * (4 * s), knee, 3.5)
            capsule(surf, shade(col, 0.7), knee, c - f * 9 + r * (5 * s), 3)
            capsule(surf, shade(col, 0.7), c + f * 4 + r * (4 * s), c + f * 7 + r * (8 * s), 2.5)
        aa_poly(surf, shade(col, 0.65), oriented_ellipse(c, f, 8, 7))
        aa_poly(surf, col, oriented_ellipse(c + LIGHT_DIR * 0.8, f, 7, 6))
        for k in (-1, 0, 1):
            aa_circle(surf, shade(col, 0.55), c - f * 2 + r * (k * 3), 1.4)
        for s in (-1, 1):
            e = c + f * 5 + r * (4 * s)
            aa_circle(surf, (196, 176, 60), e, 2.4)
            aa_circle(surf, (14, 12, 10), e, 1.2)
        return
    L = look["tail"]
    pts = [c - f * (6 + k * L / 6) + r * (math.sin(t * 6 + k) * k * 0.6) for k in range(7)]
    for a, b in zip(pts, pts[1:]):
        capsule(surf, shade(col, 0.8), a, b, 2)
    if look.get("big_ears"):                         # jerboa: black-and-white tail tuft
        aa_poly(surf, (24, 22, 20), oriented_ellipse(pts[-1], f, 3, 2.4, 8))
        aa_poly(surf, (240, 236, 226), oriented_ellipse(pts[-1] - f * 2.5, f, 2, 1.8, 8))
    if look["hop"]:                                  # long hind feet
        for s in (-1, 1):
            capsule(surf, shade(col, 1.15), c - f * 2 + r * (4 * s), c - f * 10 + r * (5 * s), 2.5)
    aa_poly(surf, shade(col, 0.7), oriented_ellipse(c, f, 8, 5.8, 14))
    aa_poly(surf, col, oriented_ellipse(c + LIGHT_DIR * 0.6, f, 7, 5, 14))
    h = c + f * 7
    aa_poly(surf, col, oriented_ellipse(h, f, 4.4, 3.5, 12))
    ear = 4 if look.get("big_ears") else 2.4
    for s in (-1, 1):
        aa_poly(surf, shade(col, 0.85), oriented_ellipse(h - f * 1.5 + r * (3.2 * s), f.rotate(40 * s), ear, ear * 0.6, 10))
        aa_poly(surf, (226, 170, 160), oriented_ellipse(h - f * 1.5 + r * (3.2 * s), f.rotate(40 * s), ear * 0.6, ear * 0.3, 8))
        aa_circle(surf, (16, 12, 10), h + f * 1.5 + r * (2.4 * s), 1.3)
        pygame.draw.aaline(surf, (230, 220, 200), h + f * 4, h + f * 5 + r * (6 * s))
    aa_circle(surf, (210, 140, 140), h + f * 4.2, 1.2)


def draw_trap(surf, c, closed):
    """Steel leg-hold trap with a chain to a stake."""
    c = V(c)
    stake = c + V(24, 12)
    pygame.draw.aalines(surf, (70, 68, 66), False, [c + (9, 3), c + (16, 10), stake])
    aa_circle(surf, (50, 40, 32), stake, 3)
    metal, rust = (112, 112, 118), (128, 86, 52)
    if closed:
        aa_poly(surf, (40, 40, 44), oriented_ellipse(c + (1, 2), V(1, 0), 15, 5))
        aa_poly(surf, metal, oriented_ellipse(c, V(1, 0), 14, 4))
        pygame.draw.aalines(surf, (60, 60, 64), False, [c + (-12 + k * 3, (-1) ** k * 2) for k in range(9)])
        return
    for k in range(2):
        gfx.aacircle(surf, int(c.x), int(c.y), 13 - k, rust if k else metal)
    for k in range(14):
        d = V(1, 0).rotate(k * 360 / 14)
        aa_poly(surf, metal, [c + d * 12.5 + d.rotate(90) * 1.5, c + d * 12.5 - d.rotate(90) * 1.5, c + d * 8.5])
    aa_circle(surf, (80, 80, 86), c, 5)
    aa_circle(surf, (130, 130, 136), c + LIGHT_DIR, 2.5)


def draw_trapped_animal(surf, c, kind, t):
    a = TRAP_ANIMALS[kind]
    jerk = V(math.sin(t * 23) * 2, math.cos(t * 17) * 1.5)     # struggling
    f = V(1, 0).rotate(math.sin(t * 2.3) * 25 - 90)
    body = V(c) + jerk - f * 8
    blit_center(surf, soft_blob(40, 30, 110), body + SHADOW_DIR * 5)
    L, W = a["size"]
    tail_end = body - f * (L + 10) + V(-f.y, f.x) * math.sin(t * 9) * 4
    capsule(surf, a["tail"], body - f * L * 0.8, tail_end, 7 if kind == "fox" else 5)
    if kind == "fox":
        aa_circle(surf, (240, 236, 226), tail_end, 3)
    aa_poly(surf, shade(a["color"], 0.7), oriented_ellipse(body, f, L, W))
    aa_poly(surf, a["color"], oriented_ellipse(body + LIGHT_DIR, f, L - 1.5, W - 1.5))
    h = body + f * (L + 4)
    aa_poly(surf, a["color"], oriented_ellipse(h, f, 7, 5.5))
    r = V(-f.y, f.x)
    if kind == "badger":
        aa_poly(surf, (240, 238, 232), oriented_ellipse(h, f, 7, 2))
    for s in (-1, 1):
        ear = oriented_ellipse(h - f * 2 + r * (4 * s), f, 7 if kind == "hare" else 3, 2.2, 8)
        aa_poly(surf, shade(a["color"], 0.8), ear)
        aa_circle(surf, (14, 12, 10), h + f * 2 + r * (2.5 * s), 1.3)
    aa_circle(surf, (20, 18, 16), h + f * 7, 1.6)


def draw_campfire(surf, c, t):
    c = V(c)
    for k in range(8):
        d = V(1, 0).rotate(k * 45)
        draw_rock_small = c + d * 20
        aa_circle(surf, (70, 66, 60), draw_rock_small + (1, 1), 5)
        aa_circle(surf, (120, 116, 108), draw_rock_small, 4.5)
    aa_circle(surf, (30, 24, 20), c, 15)
    for a in (20, 110):
        d = V(1, 0).rotate(a)
        capsule(surf, (90, 60, 36), c - d * 13, c + d * 13, 6)
    for k in range(6):
        p = c + V(math.sin(t * 7 + k * 2) * 4, math.cos(t * 9 + k) * 3)
        rad = 9 - k * 1.2 + math.sin(t * 13 + k) * 1.5
        aa_circle(surf, (255, 150 + k * 18, 40 + k * 20, 200), p, rad)


class Snake:
    def __init__(self, species, pos, prey="gerbil", bonus_ok=True):
        self.sp = species
        self.pos = V(pos)
        self.heading = random.uniform(0, math.tau)
        self.t = random.uniform(0, 10)
        self.turn_timer = 0.0
        self.state = "wander"
        self.strike_timer = 0.0
        # Design doc bonus (very rare, 200 points): a mother on eggs, a mating pair, or a snake eating prey.
        self.bonus = (random.choice(("eggs", "mating", "eating"))
                      if bonus_ok and random.random() < BONUS_CHANCE else None)
        self.prey = prey
        # Design doc: every snake has 50-100 HP. Unused in stage 1, kept for later combat.
        self.hp = random.randint(50, 100)
        self.trail = Trail(self.pos, self.heading, species["length"])
        self.ambushed = False                  # dropped from a tree onto the player
        self.coil_a0 = random.uniform(0, math.tau)
        self.seed = random.random() * 100

    def update(self, dt, bounds):
        self.t += dt
        # Bonus snakes stay put (on the nest / entwined / swallowing), which makes them findable but tense.
        if self.state != "wander" or self.bonus:
            return
        self.turn_timer -= dt
        if self.turn_timer <= 0:
            self.heading += random.uniform(-1.3, 1.3)
            self.turn_timer = random.uniform(0.8, 2.5)
        move_dir = self.heading + math.sin(self.t * 2.4) * 0.5   # serpentine, so the trail S-curves
        self.pos += V(math.cos(move_dir), math.sin(move_dir)) * self.sp["speed"] * dt
        if not bounds.inflate(-60, -60).collidepoint(self.pos):
            self.heading += math.pi
            self.pos.x = max(bounds.left + 31, min(bounds.right - 31, self.pos.x))
            self.pos.y = max(bounds.top + 31, min(bounds.bottom - 31, self.pos.y))
        self.trail.push(self.pos)

    def pose(self, cam):
        L, W = self.sp["length"], self.sp["width"]
        n = seg_count(L)
        head = self.pos - cam
        if self.state == "striking":
            d = V(math.cos(self.heading), math.sin(self.heading))
            head = head + d * (math.sin(self.t * 30) * 6)
            spine = wave_spine(head, self.heading, L * 0.8, n, self.t, W * 1.3, freq=16, k=1.1)
        elif self.state == "held":
            spine = wave_spine(head, self.heading, L, n, self.t, W * 0.9, freq=4, k=0.6)
        elif self.bonus:
            spine = coil_spine(head, self.coil_a0, L, n, 22 + W, self.t)
        else:
            spine = [p - cam for p in self.trail.spine(self.pos, n)]
        return SnakePose(spine, W)

    def tongue_out(self):
        return self.bonus != "eating" and (self.state == "striking" or (self.t + self.seed) % 2.6 < 0.3)

    def partner_pose(self, cam):
        """The second snake of a mating pair, entwined with this one."""
        L, W = self.sp["length"], self.sp["width"]
        return SnakePose(coil_spine(self.pos - cam, self.coil_a0 + 2.4, L * 0.95, seg_count(L), 16 + W,
                                    self.t + 1.3), W * 0.92)


class Critter:
    """Gerbil, jerboa, kangaroo rat or frog. Wanders, flees when you get close, freezes a bit in the light."""

    def __init__(self, kind, pos):
        self.kind, self.look = kind, CRITTERS[kind]
        self.pos = V(pos)
        self.heading = random.uniform(0, math.tau)
        self.t = random.uniform(0, 5)
        self.state = "wander"
        self.turn = 0.0
        self.pause = False
        self.moving = 0.0

    def update(self, dt, player, bounds, obstacles, lit=False):
        self.t += dt
        if self.state == "held":
            return
        away = self.pos - player.pos
        if 0 < away.length() < 170:
            self.heading = math.atan2(away.y, away.x) + math.sin(self.t * 3) * 0.5
            speed = self.look["speed"] * (0.55 if lit else 1.0)
        else:
            self.turn -= dt
            if self.turn <= 0:
                self.heading += random.uniform(-1.5, 1.5)
                self.turn = random.uniform(0.6, 2.0)
                self.pause = random.random() < 0.4
            speed = 0 if self.pause else self.look["speed"] * 0.25
        if self.look["hop"]:
            speed *= max(0.0, math.sin(self.t * 9)) * 1.8          # moves in hops
        self.pos += V(math.cos(self.heading), math.sin(self.heading)) * speed * dt
        self.moving = 1.0 if speed > 1 else 0.0
        push_out(self.pos, 6, obstacles)
        if not bounds.inflate(-40, -40).collidepoint(self.pos):
            self.heading += math.pi
            self.pos.x = clamp(self.pos.x, bounds.left + 21, bounds.right - 21)
            self.pos.y = clamp(self.pos.y, bounds.top + 21, bounds.bottom - 21)

    def draw(self, surf, cam):
        draw_critter(surf, self.pos - cam, V(math.cos(self.heading), math.sin(self.heading)), self.look, self.t,
                     self.moving)


class Trap:
    def __init__(self, pos, animal=None):
        self.pos = V(pos)
        self.animal = animal          # key into TRAP_ANIMALS, or None for an empty, open trap
        self.closed = animal is not None
        self.t = random.uniform(0, 10)


class Friend:
    """Stage 3: sits by a campfire until you talk to them, then follows you and points out snakes."""

    def __init__(self, pos, joined):
        self.pos = V(pos)
        self.joined = joined
        self.facing = V(0, 1)
        self.walk = 0.0
        self.moving = 0.0
        self.target = None
        self.t = 0.0

    def update(self, dt, player, snakes, obstacles):
        self.t += dt
        if not self.joined:
            to = player.pos - self.pos
            if to.length() < 260:
                self.facing = to.normalize()
            return
        goal = player.pos - player.facing * 55 + V(-player.facing.y, player.facing.x) * 38
        to = goal - self.pos
        d = to.length()
        if d > 8:
            step = min(d, (260 if d > 120 else 170) * dt)
            self.pos += to / d * step
            self.walk += step * 0.12
            self.moving = min(1.0, self.moving + dt * 8)
        else:
            self.moving = max(0.0, self.moving - dt * 8)
        push_out(self.pos, PLAYER_RADIUS, obstacles)
        near = [s for s in snakes if s.state == "wander" and s.pos.distance_to(self.pos) < 520]
        self.target = min(near, key=lambda s: s.pos.distance_to(self.pos)) if near else None
        if self.target:
            self.facing = (self.target.pos - self.pos).normalize()
        elif d > 8:
            self.facing = to / d

    def draw(self, surf, sp, light):
        draw_person(surf, sp, self.facing, self.walk, self.moving, shirt=(70, 110, 150), hat=(196, 58, 48),
                    pack=(96, 64, 40), hook=self.joined, light=light, cap=True)


class Bull:
    """Final boss: walks up, paws the ground (telegraph), then charges in a straight line.
    Hitting a wall stuns it - that is the moment to hit back."""
    COLOR = (74, 46, 32)

    def __init__(self, pos):
        self.pos = V(pos)
        self.hp = BULL_HP
        self.heading = math.pi / 2
        self.t = 0.0
        self.state = "approach"
        self.timer = 2.0
        self.dir = V(0, 1)
        self.speed = 0.0
        self.hit_cd = 0.0
        self.flash = 0.0
        self.walk = 0.0

    def update(self, dt, player, arena):
        self.t += dt
        self.timer -= dt
        self.hit_cd = max(0, self.hit_cd - dt)
        self.flash = max(0, self.flash - dt)
        to_p = player.pos - self.pos
        f = V(math.cos(self.heading), math.sin(self.heading))
        if self.state == "approach":
            if to_p.length_squared() > 1:
                want = to_p.normalize()
                f = f.lerp(want, min(1, dt * 3)).normalize()
                self.pos += f * 70 * dt
                self.walk += 70 * dt * 0.08
            if self.timer <= 0:
                self.state, self.timer = "paw", 1.0
        elif self.state == "paw":
            if to_p.length_squared() > 1:
                f = to_p.normalize()
            self.walk += dt * 6
            if self.timer <= 0:
                self.state, self.timer, self.dir, self.speed = "charge", 1.5, V(f), 0.0
        elif self.state == "charge":
            self.speed = min(640, self.speed + 1400 * dt)
            self.pos += self.dir * self.speed * dt
            self.walk += self.speed * dt * 0.06
            f = V(self.dir)
            inner = arena.inflate(-110, -110)
            if not inner.collidepoint(self.pos):
                self.state, self.timer = "stunned", 1.8
            elif self.timer <= 0:
                self.state, self.timer = "recover", 0.8
        elif self.state in ("stunned", "recover") and self.timer <= 0:
            self.state, self.timer = "approach", random.uniform(1.2, 2.2)
        self.heading = math.atan2(f.y, f.x)
        self.pos.x = clamp(self.pos.x, arena.left + 55, arena.right - 55)
        self.pos.y = clamp(self.pos.y, arena.top + 55, arena.bottom - 55)
        if self.pos.distance_to(player.pos) < 58 and self.hit_cd <= 0 and self.state != "stunned":
            player.hurt(BULL_HIT)
            if to_p.length_squared() > 1:
                player.pos += to_p.normalize() * 70          # thrown aside
            self.hit_cd = 1.2

    def shadow(self, layer):
        f = V(math.cos(self.heading), math.sin(self.heading))
        pygame.draw.polygon(layer, (0, 0, 0, SHADOW_ALPHA), oriented_ellipse(self.pos + SHADOW_DIR * 12, f, 70, 40, 20))

    def draw(self, surf):
        f = V(math.cos(self.heading), math.sin(self.heading))
        r = V(-f.y, f.x)
        c = self.pos + (V(random.uniform(-2, 2), random.uniform(-2, 2)) if self.state == "paw" else V())
        col = mix(self.COLOR, (255, 255, 255), min(1, self.flash / 0.12))
        moving = 1 if self.state in ("approach", "charge", "paw") else 0
        if self.state in ("paw", "charge"):               # dust kicked up from the hooves
            for i in range(10):
                age = (self.t * 2 + i / 10) % 1
                p = c - f * (50 + age * 60) + r * math.sin(i * 2.7) * 30
                aa_circle(surf, (190, 140, 100, int(90 * (1 - age))), p, 6 + age * 18)
        for fx, side, ph in ((32, -1, 0), (32, 1, math.pi), (-32, -1, math.pi), (-32, 1, 0)):
            foot = c + f * (fx + math.sin(self.walk + ph) * 9 * moving) + r * (24 * side)
            aa_poly(surf, shade(col, 0.5), oriented_ellipse(foot, f, 10, 6.5, 12))
            aa_poly(surf, (26, 22, 20), oriented_ellipse(foot + f * 6, f, 4, 5, 10))
        base = c - f * 58
        tip = base - f * 22 + r * (math.sin(self.t * 3) * 12)
        capsule(surf, shade(col, 0.7), base, tip, 4)
        aa_poly(surf, (30, 24, 20), oriented_ellipse(tip, f, 5, 4, 10))
        aa_poly(surf, shade(col, 0.6), oriented_ellipse(c, f, 62, 35, 26))
        aa_poly(surf, col, oriented_ellipse(c + LIGHT_DIR * 2, f, 58, 31, 26))
        aa_poly(surf, shade(col, 1.18), oriented_ellipse(c + f * 18 + LIGHT_DIR * 3, f, 24, 21, 18))     # hump
        aa_poly(surf, shade(col, 1.3), oriented_ellipse(c + LIGHT_DIR * 6, f, 40, 5, 14))
        h = c + f * 64
        for s in (-1, 1):                                  # horns
            pts = [h - f * 4 + r * (13 * s), h + r * (30 * s) - f * 2, h + r * (37 * s) + f * 12, h + r * (31 * s) + f * 25]
            for (a, b), w in zip(zip(pts, pts[1:]), (8, 6, 4)):
                capsule(surf, (226, 214, 188), a, b, w)
            aa_circle(surf, (60, 52, 44), pts[-1], 2)
            aa_poly(surf, shade(col, 0.8), oriented_ellipse(h - f * 8 + r * (21 * s), r * s, 8, 4, 10))
        aa_poly(surf, shade(col, 0.65), oriented_ellipse(h, f, 22, 18, 18))
        aa_poly(surf, col, oriented_ellipse(h + LIGHT_DIR, f, 20, 16, 18))
        aa_poly(surf, (122, 94, 78), oriented_ellipse(h + f * 16, f, 9, 13, 14))
        for s in (-1, 1):
            aa_circle(surf, (36, 26, 22), h + f * 21 + r * (5 * s), 2.4)
            eye = (230, 60, 40) if self.state in ("paw", "charge") else (20, 16, 14)
            aa_circle(surf, eye, h + f * 4 + r * (12 * s), 2.6)
        if self.state == "stunned":                         # dizzy stars
            for k in range(4):
                a = self.t * 5 + k * math.tau / 4
                p = h + V(math.cos(a), math.sin(a) * 0.5) * 26 - V(0, 18)
                aa_circle(surf, (255, 226, 90), p, 3.5)


class MotherSnake:
    """Boss: approaches, telegraphs with a shake, then lunges in a straight line."""
    LENGTH, WIDTH = 230, 38

    def __init__(self, pos):
        self.pos = V(pos)
        self.hp = BOSS_HP
        self.heading = math.pi / 2
        self.t = 0.0
        self.state = "approach"
        self.timer = 2.0
        self.lunge_dir = V()
        self.hit_cd = 0.0
        self.flash = 0.0
        self.trail = Trail(self.pos, self.heading, self.LENGTH)

    def update(self, dt, player, arena):
        self.t += dt
        self.timer -= dt
        self.hit_cd = max(0, self.hit_cd - dt)
        self.flash = max(0, self.flash - dt)
        to_p = player.pos - self.pos
        if self.state == "approach":
            if to_p.length_squared():
                self.heading = math.atan2(to_p.y, to_p.x)
                self.pos += to_p.normalize().rotate(math.degrees(math.sin(self.t * 2.2) * 0.4)) * 60 * dt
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
        self.trail.push(self.pos)
        if self.pos.distance_to(player.pos) < 46 and self.hit_cd <= 0:
            player.hurt(BOSS_HIT)
            self.hit_cd = 1.0

    def pose(self):
        spine = self.trail.spine(self.pos, seg_count(self.LENGTH))
        if self.state == "windup":
            shake = V(random.uniform(-4, 4), random.uniform(-4, 4))
            spine = [p + shake * (1 - i / len(spine)) for i, p in enumerate(spine)]
        return SnakePose(spine, self.WIDTH)


class BabySnake:
    def __init__(self, pos):
        self.pos = V(pos)
        self.hp = BABY_HP
        self.heading = 0.0
        self.t = random.uniform(0, 5)
        self.hit_cd = 0.0
        self.trail = Trail(self.pos, random.uniform(0, math.tau), 45)

    def update(self, dt, player):
        self.t += dt
        self.hit_cd = max(0, self.hit_cd - dt)
        to_p = player.pos - self.pos
        if to_p.length_squared() > 1:
            self.heading = math.atan2(to_p.y, to_p.x)
            self.pos += to_p.normalize().rotate(math.degrees(math.sin(self.t * 7) * 0.45)) * 85 * dt
        self.trail.push(self.pos)
        if to_p.length() < 26 and self.hit_cd <= 0:
            player.hurt(BABY_HIT)
            self.hit_cd = 1.0

    def pose(self):
        return SnakePose(self.trail.spine(self.pos, seg_count(45)), 10)


# ---------------------------------------------------------------- house items ---
HOUSE_ITEMS = {
    "boots": dict(label="נעלי טיולים", pos=(455, 628), required=True),
    "bag": dict(label="שק לנחשים", pos=(250, 520), required=True),
    "hook": dict(label="מקל נחשים", pos=(830, 520), required=True),
    "book": dict(label="ספר זיהוי נחשים", pos=(900, 170), required=False),
    "medkit": dict(label="ערכת עזרה ראשונה", pos=(700, 560), required=False),
    "antivenom": dict(label="נסיוב נגד ארס", pos=(905, 390), required=False),
}
HOUSE_DOOR = V(550, 640)
HOUSE_RECTS = [pygame.Rect(r) for r in (
    (108, 96, 178, 78), (296, 104, 40, 40), (84, 260, 38, 150), (450, 260, 200, 110),     # bed, stand, wardrobe, table
    (412, 296, 32, 38), (656, 296, 32, 38), (530, 224, 40, 30), (530, 376, 40, 30),       # chairs
    (640, 100, 140, 80), (850, 96, 110, 34))]                                            # terrarium, bookshelf
HOUSE_CIRCLES = [(V(c), 17) for c in ((122, 632), (978, 632), (978, 128))]               # potted plants
TERRARIUM = V(710, 140)
CAR_POS = V(220, 260)
CAR_CIRCLES = [(CAR_POS + (-36, 0), 30), (CAR_POS, 30), (CAR_POS + (36, 0), 30)]
PLAYER_RADIUS = 14


def draw_item(surf, key, pos):
    c = V(pos)
    if key == "boots":                      # a pair of hiking boots standing side by side (3/4 view)
        blit_center(surf, soft_blob(50, 16, 130), c + V(3, 12))
        for dx, dy in ((-9, 0), (7, 5)):
            b = c + V(dx, dy + 10)
            leather, dark = (126, 84, 50), (78, 52, 32)
            pts = [b + V(-9, 0), b + V(13, 0), b + V(16, -4), b + V(13, -9), b + V(3, -11), b + V(1, -26),
                   b + V(-9, -26), b + V(-10, -6)]
            aa_poly(surf, dark, [p + V(0.8, 0.8) for p in pts])
            aa_poly(surf, leather, pts)
            aa_poly(surf, (150, 104, 64), [b + V(-7, -24), b + V(-1, -24), b + V(-2, -6), b + V(-7, -6)])
            aa_poly(surf, (40, 30, 24), [b + V(-10, -3), b + V(15, -3), b + V(16, 1), b + V(-10, 1)])     # sole
            aa_poly(surf, (34, 24, 18), oriented_ellipse(b + V(-4, -26), V(1, 0), 5.5, 2, 10))       # opening
            for k in range(4):                                                                   # laces
                y = -10 - k * 4
                pygame.draw.aaline(surf, (228, 216, 190), b + V(0, y), b + V(4, y + 2))
            aa_circle(surf, (200, 180, 120), b + V(2, -22), 1.2)
    elif key == "bag":                      # canvas snake sack standing up, drawstring tied
        rng = random.Random(4)
        blit_center(surf, soft_blob(48, 16, 130), c + V(4, 12))
        b = c + V(0, 12)
        outline = [b + V(-18, -2), b + V(-21, -14), b + V(-17, -26), b + V(-7, -33), b + V(-5, -37),
                   b + V(-10, -44), b + V(0, -41), b + V(10, -45), b + V(5, -37), b + V(7, -33),
                   b + V(17, -26), b + V(21, -14), b + V(18, -2), b + V(0, 1)]
        aa_poly(surf, (132, 118, 86), outline)
        aa_poly(surf, (192, 178, 136), [b + V(-16, -4), b + V(-19, -14), b + V(-15, -25), b + V(-6, -31),
                                        b + V(4, -31), b + V(6, -16), b + V(2, -3)])
        aa_poly(surf, (214, 202, 164), oriented_ellipse(b + V(-8, -18), V(0, 1), 8, 4, 10))
        for k in range(6):
            x = -14 + k * 6
            pygame.draw.aaline(surf, (150, 136, 100), b + V(x, -4), b + V(x * 0.6 + rng.uniform(-2, 2), -28))
        pygame.draw.line(surf, (96, 72, 44), b + V(-7, -35), b + V(7, -35), 3)
        pygame.draw.aalines(surf, (96, 72, 44), False, [b + V(5, -35), b + V(12, -30), b + V(14, -22)])
    elif key == "hook":
        a, b = c + V(-40, 22), c + V(36, -20)
        capsule(surf, (0, 0, 0, 70), a + (5, 6), b + (5, 6), 5)
        capsule(surf, (60, 60, 64), a, b, 5)
        capsule(surf, (190, 192, 198), a + LIGHT_DIR, b + LIGHT_DIR, 2)
        capsule(surf, (26, 26, 28), a - (b - a).normalize() * 2, a + (b - a) * 0.22, 8)
        d = (b - a).normalize()
        pd = V(-d.y, d.x)
        center = b + pd * 7
        v0 = -pd * 7
        sgn = 1 if v0.rotate(90).dot(d) > 0 else -1
        hook = [center + v0.rotate(sgn * k * 22) for k in range(9)]
        for p, q in zip(hook, hook[1:]):
            capsule(surf, (150, 152, 158), p, q, 4)
    elif key == "book":
        f = V(1, 0).rotate(-10)
        r = V(-f.y, f.x)

        def quad(cen, hw, hh):
            return [cen - f * hw - r * hh, cen + f * hw - r * hh, cen + f * hw + r * hh, cen - f * hw + r * hh]

        blit_center(surf, soft_blob(40, 50, 120), c + SHADOW_DIR * 5)
        aa_poly(surf, (232, 226, 206), quad(c + V(2, 2), 15, 20))
        for k in range(3):
            pygame.draw.aaline(surf, (196, 188, 166), c + f * 16 + r * (-18 + k * 2), c + f * 16 + r * (18 - k * 2))
        aa_poly(surf, (30, 72, 54), quad(c, 15, 20))
        aa_poly(surf, (40, 92, 68), quad(c + LIGHT_DIR, 13, 18))
        aa_poly(surf, (22, 54, 40), quad(c - f * 13, 2.5, 20))
        aa_poly(surf, (210, 176, 84), quad(c - r * 10, 9, 2))
        pygame.draw.aalines(surf, (210, 176, 84), False,
                            [c + f * (math.sin(k * 0.9) * 5) + r * (k * 2 - 4) for k in range(9)])
    elif key == "medkit":                   # red first-aid case with a handle
        tp, fr = box3(surf, pygame.Rect(c.x - 20, c.y - 2, 40, 18), 18, (226, 56, 54), (184, 34, 38), 4)
        pygame.draw.rect(surf, (250, 248, 244), (fr.centerx - 2, fr.top + 3, 4, 12))
        pygame.draw.rect(surf, (250, 248, 244), (fr.centerx - 6, fr.top + 7, 12, 4))
        pygame.draw.rect(surf, (250, 248, 244), (tp.centerx - 2, tp.top + 4, 4, 10))
        pygame.draw.rect(surf, (250, 248, 244), (tp.centerx - 5, tp.top + 7, 10, 4))
        pygame.draw.rect(surf, (90, 20, 20), (tp.centerx - 8, tp.top - 4, 16, 6), 2, border_radius=3)
    elif key == "antivenom":
        tp, fr = box3(surf, pygame.Rect(c.x - 22, c.y, 44, 14), 8, (138, 98, 64), (104, 70, 44), 2)
        for k in range(4):                   # vials standing in a wooden rack
            draw_vial_icon(surf, V(tp.left + 7 + k * 10, tp.top - 12), 0.95)
        pygame.draw.rect(surf, (124, 88, 58), (tp.left, tp.top + 2, tp.w, 4))


def draw_medkit_icon(surf, c, s=1.0):
    c = V(c)
    blit_center(surf, soft_blob(int(40 * s), int(30 * s), 120), c + SHADOW_DIR * 5 * s)
    box = pygame.Rect(0, 0, 36 * s, 26 * s)
    box.center = c
    pygame.draw.rect(surf, (150, 26, 30), box.inflate(2, 2), border_radius=int(5 * s))
    pygame.draw.rect(surf, (214, 44, 44), box, border_radius=int(5 * s))
    pygame.draw.rect(surf, (236, 90, 86), (box.left + 3 * s, box.top + 2 * s, box.w - 6 * s, 5 * s), border_radius=3)
    pygame.draw.rect(surf, (250, 248, 244), (c.x - 3 * s, c.y - 9 * s, 6 * s, 18 * s))
    pygame.draw.rect(surf, (250, 248, 244), (c.x - 9 * s, c.y - 3 * s, 18 * s, 6 * s))
    pygame.draw.rect(surf, (90, 20, 20), (c.x - 6 * s, box.top - 4 * s, 12 * s, 5 * s), 2, border_radius=2)


def draw_vial_icon(surf, top, s=1.0):
    """Glass vial with amber antivenom, standing with its cap at top."""
    t = V(top)
    body = pygame.Rect(0, 0, 7 * s, 16 * s)
    body.midtop = (t.x, t.y + 3 * s)
    pygame.draw.rect(surf, (200, 220, 230), body, border_radius=int(3 * s))
    pygame.draw.rect(surf, (226, 160, 50), (body.left + 1, body.top + 6 * s, body.w - 2, body.h - 7 * s),
                     border_radius=int(2 * s))
    pygame.draw.rect(surf, (60, 110, 170), (t.x - 4 * s, t.y, 8 * s, 4 * s), border_radius=1)
    pygame.draw.line(surf, (255, 255, 255), (body.left + 2, body.top + 2), (body.left + 2, body.bottom - 3))


# --------------------------------------------------------------------- game ---
class Game:
    def __init__(self, screen):
        self.screen = screen
        self.player_name = ""                 # asked once on launch; kept when replaying after R
        self.clock = pygame.time.Clock()
        self.time = 0.0
        self.mouse_t = -99.0                  # last time the mouse was used (for facing)
        self.guide_list = [sp for st in STAGES for sp in st["species"]]
        self.guide_i = 0
        self.guide_photos = {}
        try:
            with open(os.path.join(GUIDE_DIR, "credits.json"), encoding="utf-8") as fh:
                self.guide_credits = json.load(fh)
        except (OSError, ValueError):
            self.guide_credits = {}           # no photos downloaded: the book draws the snake instead
        self.darkness = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self.shadow_layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self.tint = opaque_surface((WIDTH, HEIGHT))
        self.house_bg = build_house()
        self.worlds = {}                      # stage index -> (texture, obstacles, trees); built on first visit
        self.arena = pygame.Rect(60, 90, WIDTH - 120, HEIGHT - 150)
        self.arena_bgs = {}
        self.beam = build_beam()
        self.small_beam = build_beam(300, 0.42)
        self.halo = radial_gradient(110, (0, 0, 0), 150, 0, 1.4)
        self.shaft = radial_gradient(430, (0, 0, 0), 180, 0, 1.2)
        self.fire_light = radial_gradient(170, (0, 0, 0), 210, 0, 1.2)
        self.lantern = radial_gradient(110, (0, 0, 0), 170, 0, 1.4)
        self.vignette = build_vignette()
        self.dizzy_vignette = build_vignette(255)
        self.sky, self.drive_layers, self.road, self.ground = build_drive_layers()
        self.tinted = {}                      # drive scenery recoloured per continent
        for st in STAGES:                     # built up front so the first drive never hitches
            self.drive_scenery(st["drive_tint"])
        self.world_map = build_world_map()
        self.inset_sky = vertical_gradient(380, 190, [(0, (70, 120, 190)), (1, (170, 206, 236))])
        self.end_bg = vertical_gradient(WIDTH, HEIGHT, [(0, (16, 12, 22)), (1, (54, 34, 24))])
        # sound effects + music, all synthesized (see sound.py); silent in the headless tests
        headless = os.environ.get("SDL_VIDEODRIVER") == "dummy"
        self.audio = Audio(enabled=not headless, settings_path=None if headless else SETTINGS_PATH)
        self.prev_state, self.blip_i = None, -1
        self.menu_open, self.menu_i = False, 0
        self.confirm_quit = False
        if os.environ.get("SNAKES_LANG") in ("he", "en"):         # e.g. SNAKES_LANG=en python main.py
            self.audio.settings["lang"] = os.environ["SNAKES_LANG"]
        self.apply_lang()
        self.reset()

    # ---------------------------------------------------------------- setup
    def reset(self):
        self.player = Player(550, 420)
        self.items_left = set(HOUSE_ITEMS)
        self.stage_i = 0
        self.pet, self.pet_fed = None, False
        self.friend = None
        self.msg, self.msg_timer, self.msg_total = "", 0.0, 1.0
        self.snakes, self.critters, self.traps, self.trees = [], [], [], []
        self.cave = None
        self.timer = 0.0
        self.story = None                      # Story() in story mode, None in free play
        self.dialog, self.dialog_chars = deque(), 0.0
        self.title_choice = 0
        self.quests_open, self.quests_roll = False, 0.0      # mission log: Tab rolls it open / closed
        self.start_title()
        if not self.player_name:               # first launch: ask the player's name before the title screen
            self.state = "name"

    def start_title(self):
        """Start screen: the Asia desert at golden hour with real snakes slithering through it."""
        self.state = "title"
        self.load_world()
        area = pygame.Rect(420, 300, 1300, 900)
        self.title_area = area
        picks = [SPECIES_ASIA[6], SPECIES_AFRICA[7], SPECIES_AMERICA[9], SPECIES_EUROPE[6], SPECIES_ASIA[5],
                 SPECIES_AMERICA[0], SPECIES_AFRICA[3]]
        rng = random.Random(4)
        self.title_snakes = [Snake(sp, (rng.uniform(area.left + 80, area.right - 80),
                                        rng.uniform(area.top + 80, area.bottom - 80)), bonus_ok=False)
                             for sp in picks]

    @property
    def stage(self):
        return STAGES[self.stage_i]

    def say(self, text, secs=3.0):
        self.msg, self.msg_timer, self.msg_total = text, secs, secs

    def start_house(self):
        self.state = "house"
        p = self.player
        p.pos, p.held, p.stuck = V(550, 420), None, 0.0
        p.poison, p.poison_kind, p.constrict = 0.0, None, 0.0      # treated at home
        if "medkit" in p.inventory:
            p.medkit_uses = MEDKIT_USES
        if "antivenom" in p.inventory:
            p.antivenom = ANTIVENOM_DOSES
        self.pet_fed = False
        self.stage_earned = 0
        if self.story:
            self.story_once(f"intro{self.stage_i}", self.story_chapter()["home_intro"])
        if self.stage_i == 0:
            self.say("התארגנו לטיול! אספו ציוד עם Enter", 5)
        else:
            self.say(f"שלב {self.stage_i + 1}: {self.stage['title']}. אפשר לטפל בנחש בטרריום, ואז לאוטו", 6)

    def load_world(self):
        if self.stage_i not in self.worlds:
            st = self.stage
            if st["biome"] == "desert":
                bg, obstacles = build_desert_bg(st)
                trees = []
            else:
                bg, trees, obstacles = build_forest_bg(FOREST_PALETTES[st["forest"]], st["seed"])
            draw_car_top(bg, CAR_POS)
            self.worlds[self.stage_i] = (bg, obstacles + CAR_CIRCLES, trees)
        return self.worlds[self.stage_i]

    def start_field(self):
        st = self.stage
        self.state = "field"
        self.world = pygame.Rect(0, 0, WORLD_W, WORLD_H)
        self.base_bg, self.obstacles, self.trees = self.load_world()
        self.bg = self.base_bg
        for t in self.trees:
            t["hidden"] = None
        p = self.player
        p.pos, p.held, p.stuck = V(300, 300), None, 0.0
        self.day_left = NIGHT_WAIT_SECONDS
        self.night = False
        self.goal_done = False
        self.snakes, self.critters, self.runners = [], [], []
        self.cave = None
        self.prints = deque(maxlen=160)
        self.alert = None
        self.ambush_cd = 0.0
        self.traps = self.make_traps() if st["traps"] else []
        self.campfire = V(860, 680) if st["friend"] == "meet" else None
        if self.friend and self.friend.joined or st["friend"] == "with":
            self.friend = Friend(p.pos + (-40, 40), joined=True)
        elif st["friend"] == "meet":
            self.friend = Friend(self.campfire + (-34, -10), joined=False)
        else:
            self.friend = None
        self.cam = self.camera()
        if self.story:
            self.story_once(f"arrive{self.stage_i}", self.story_chapter()["arrive"])
        where = "למדבר" if st["biome"] == "desert" else "ליער"
        tip = " זהירות ממלכודות של ציידים!" if st["traps"] else ""
        self.say(f"הגענו {where}. מחכים ללילה - אז הנחשים יוצאים.{tip}", 5)

    def make_traps(self):
        traps = []
        kinds = list(TRAP_ANIMALS)
        for i in range(34):
            for _ in range(40):
                pos = V(random.uniform(150, WORLD_W - 150), random.uniform(150, WORLD_H - 150))
                if pos.distance_to(V(300, 300)) > 420 and all(pos.distance_to(c) > r + 40 for c, r in self.obstacles) \
                        and all(pos.distance_to(t.pos) > 120 for t in traps):
                    break
            traps.append(Trap(pos, random.choice(kinds) if i < 5 else None))
        return traps

    def start_boss(self):
        self.state = "boss"
        p = self.player
        p.pos, p.held = V(WIDTH / 2, HEIGHT - 110), None
        kind = "cave" if self.stage["boss"] == "mother" else "canyon"
        if kind not in self.arena_bgs:
            self.arena_bgs[kind] = build_arena(self.arena, kind)
        self.arena_bg = self.arena_bgs[kind]
        if self.stage["boss"] == "mother":
            self.boss = MotherSnake((WIDTH / 2, 200))
            self.babies = [BabySnake((WIDTH / 2 + math.cos(a) * 120, 220 + math.sin(a) * 60))
                           for a in (0.3, 1.6, 2.9, 4.4)]
            self.say("אמא הנחשה הגדולה! רווח = מכה עם המקל", 5)
        else:
            self.boss = Bull(V(WIDTH / 2, 220))
            self.babies = []
            self.say("השור הגדול! זוזו הצידה כשהוא מסתער, ותכו כשהוא מסוחרר", 6)

    def spawn_snake(self):
        st = self.stage
        sp = random.choices(st["species"], weights=[s["weight"] for s in st["species"]])[0]
        if sp["arboreal"] and self.trees:          # tree snakes hide in the canopy and drop on you
            free = [t for t in self.trees if not t["hidden"] and t["pos"].distance_to(self.player.pos) > 300]
            if free:
                random.choice(free)["hidden"] = sp
            return
        for _ in range(30):
            pos = V(random.uniform(80, WORLD_W - 80), random.uniform(80, WORLD_H - 80))
            if pos.distance_to(self.player.pos) > 350 and all(pos.distance_to(c) > r + 20 for c, r in self.obstacles):
                self.snakes.append(Snake(sp, pos, prey=random.choice(st["critters"])))
                return

    def spawn_critter(self):
        for _ in range(30):
            pos = V(random.uniform(80, WORLD_W - 80), random.uniform(80, WORLD_H - 80))
            if pos.distance_to(self.player.pos) > 300:
                self.critters.append(Critter(random.choice(self.stage["critters"]), pos))
                return

    def hidden_count(self):
        return sum(1 for t in self.trees if t["hidden"])

    # --------------------------------------------------------------- events
    def handle_key(self, key):
        if self.confirm_quit:                  # "Exit the game?" - Enter / Y yes, Esc / N no
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_y):
                self.quit_game()
            elif key in (pygame.K_ESCAPE, pygame.K_n):
                self.confirm_quit = False
                self.audio.play("ui_move")
            return
        if self.menu_open:
            self.menu_key(key)
            return
        if key == pygame.K_ESCAPE and self.state != "guide":
            self.open_menu()
            return
        if self.dialog:                        # a conversation is open: Enter/Space continue, Tab skips it
            if key in (pygame.K_RETURN, pygame.K_SPACE):
                if self.dialog_chars < len(self.dialog[0][1]):
                    self.dialog_chars = 1e9
                else:
                    self.dialog.popleft()
                    self.dialog_chars = 0.0
            elif key == pygame.K_TAB:
                self.dialog.clear()
            elif key == pygame.K_m:
                self.say(self.audio.toggle())
            return
        if key == pygame.K_TAB and self.story and self.state in ("house", "field"):
            self.quests_open = not self.quests_open
            return
        if self.state == "name":
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.player_name = self.player_name.strip()
                if self.player_name:
                    self.state = "title"
                    self.audio.play("ui_select")
                else:
                    self.audio.play("deny")
            elif key == pygame.K_TAB:
                self.toggle_lang()
            elif key == pygame.K_BACKSPACE:
                if self.player_name:
                    self.audio.play("erase")
                self.player_name = self.player_name[:-1]
            return
        if key == pygame.K_m:                  # quick mute / unmute (volumes are in the Esc menu)
            self.say(self.audio.toggle())
            return
        if self.state == "title":
            n = len(TITLE_BUTTONS)
            fwd = (pygame.K_DOWN, pygame.K_s) + ((pygame.K_LEFT, pygame.K_a) if rtl() else (pygame.K_RIGHT, pygame.K_d))
            back = (pygame.K_UP, pygame.K_w) + ((pygame.K_RIGHT, pygame.K_d) if rtl() else (pygame.K_LEFT, pygame.K_a))
            if key in fwd or key in back:              # buttons run in reading order: right-to-left in Hebrew
                self.title_choice = (self.title_choice + (1 if key in fwd else -1)) % n
                self.audio.play("ui_move")
            elif pygame.K_1 <= key < pygame.K_1 + n:
                self.title_choice = key - pygame.K_1
                self.audio.play("ui_move")
            elif key == pygame.K_TAB:
                self.toggle_lang()
            elif key in (pygame.K_RETURN, pygame.K_SPACE):
                if self.title_choice == 2:
                    self.ask_quit()
                    return
                self.story = Story() if self.title_choice == 0 else None
                self.audio.play("ui_select")
                self.start_house()
            return
        if self.state == "guide":
            self.guide_key(key)
            return
        if key == pygame.K_b and self.state in ("house", "field"):
            self.open_guide()
            return
        if key == SECRET_SKIP_KEY and self.state not in ("dead", "won"):
            mods = pygame.key.get_mods()
            if mods & pygame.KMOD_CTRL and mods & pygame.KMOD_SHIFT:
                self.secret_skip()
                return
        if self.state in ("dead", "won"):
            if key == pygame.K_r:
                self.reset()
            return
        if self.state == "clear":
            if key in (pygame.K_RETURN, pygame.K_SPACE):
                self.audio.play("ui_select")
                self.start_travel([("flight_home", 3.0)], self.next_stage)
            return
        if self.state == "travel":
            if key in (pygame.K_RETURN, pygame.K_SPACE):
                self.timer = 0                 # skip this part of the trip
            return
        if self.state == "cage":
            return
        if key == pygame.K_h:
            self.buy_health()
        elif key == pygame.K_f:
            self.use_medkit()
        elif key == pygame.K_v:
            self.use_antivenom()
        if self.state == "house" and key == pygame.K_RETURN:
            self.house_interact()
        elif self.state == "field":
            self.field_key(key)
        elif self.state == "boss" and key == pygame.K_SPACE:
            self.hook_attack()

    def secret_skip(self):
        """Secret key: finish the current stage instantly. Gear, points and pets are kept."""
        p = self.player
        p.held, p.stuck, p.poison, p.poison_kind, p.constrict = None, 0.0, 0.0, None, 0.0
        self.alert = None
        if self.stage_i >= len(STAGES) - 1:
            self.state = "won"
            return
        self.stage_i += 1
        self.start_house()
        self.say(f"דילוג סודי! עברתם לשלב {self.stage_i + 1}: {self.stage['title']}", 4)

    # ------------------------------------------------------------ story mode
    def talk(self, lines):
        for speaker, text in lines or ():
            self.dialog.append((speaker, self.personal(tr(text))))   # translated whole, so the typewriter fits

    def personal(self, text):
        """Fill the player's name into a dialogue line ('{name}'), tidying up if no name was given."""
        if self.player_name:
            return text.replace("{name}", self.player_name)
        return text.replace(" {name}", "").replace("{name}, ", "").replace("{name}", "")

    def story_once(self, key, lines):
        if self.story and key not in self.story.seen:
            self.story.seen.add(key)
            self.talk(lines)

    def story_chapter(self):
        return STORY[self.stage_i]

    def story_quests(self, phase=None):
        if not self.story:
            return []
        if phase is None:
            here = self.guide_prev if self.state == "guide" else self.state
            phase = "home" if here == "house" else "field"
        return self.story_chapter()[phase]

    def story_ready(self, phase="field"):
        return all(q["id"] in self.story.done for q in self.story_quests(phase) if not q["optional"])

    def story_event(self, name, **kw):
        """Something happened in the game: tick off any mission it completes."""
        if not self.story:
            return
        ch = self.story_chapter()
        finished = False
        for q in ch["home"] + ch["field"]:
            if q["id"] in self.story.done or q["event"] != name or not q["test"](self, kw):
                continue
            self.story.done.add(q["id"])
            finished = True
            self.say(f"משימה הושלמה: {q['text']}", 3)
            if q["line"]:
                self.talk([q["line"]])
        if finished and self.state == "field":
            self.check_goal()

    def open_guide(self):
        p = self.player
        if "book" not in p.inventory:
            self.say("צריך את ספר זיהוי הנחשים - הוא נמצא בבית")
            return
        last = p.caught_species[-1] if p.caught_species else None
        if last in self.guide_list:
            self.guide_i = self.guide_list.index(last)
        else:
            self.guide_i = self.guide_list.index(self.stage["species"][0])
        self.guide_prev, self.state = self.state, "guide"
        self.audio.play("page")
        self.story_event("guide")

    def guide_key(self, key):
        n = len(self.guide_list)
        if key in (pygame.K_b, pygame.K_ESCAPE):
            self.state = self.guide_prev
        elif key in (pygame.K_LEFT, pygame.K_a):          # Hebrew book: the next page is to the left
            self.guide_i = (self.guide_i + 1) % n
            self.audio.play("page")
        elif key in (pygame.K_RIGHT, pygame.K_d):
            self.guide_i = (self.guide_i - 1) % n
            self.audio.play("page")
        elif pygame.K_1 <= key <= pygame.K_4:
            self.guide_i = self.guide_list.index(STAGES[key - pygame.K_1]["species"][0])
            self.audio.play("page")

    def next_stage(self):
        self.stage_i += 1
        self.start_house()

    def start_travel(self, phases, then):
        """Non-interactive trip made of timed phases: drive_out, flight, drive_in, flight_home."""
        self.state = "travel"
        self.phases, self.phase_i, self.after_travel = phases, 0, then
        self.timer = phases[0][1]

    def use_medkit(self):
        p = self.player
        if "medkit" not in p.inventory or p.medkit_uses <= 0 or p.hp >= PLAYER_MAX_HP:
            self.audio.play("deny")
        else:
            self.audio.play("heal")
        if "medkit" not in p.inventory:
            self.say("אין לכם ערכת עזרה ראשונה - היא נמצאת בבית")
        elif p.medkit_uses <= 0:
            self.say("ערכת העזרה הראשונה ריקה - תתמלא כשתחזרו הביתה")
        elif p.hp >= PLAYER_MAX_HP:
            self.say("החיים כבר במקסימום")
        else:
            p.medkit_uses -= 1
            p.hp = min(PLAYER_MAX_HP, p.hp + MEDKIT_HEAL)
            self.say(f"חבשתם את עצמכם: +{MEDKIT_HEAL} חיים (נשארו {p.medkit_uses})")

    def use_antivenom(self):
        p = self.player
        if p.poison <= 0 or p.poison_kind == "mild" or p.antivenom <= 0:
            self.audio.play("deny")
        if p.poison <= 0:
            self.say("אתם לא מורעלים - שמרו את הנסיוב להכשה")
        elif p.poison_kind == "mild":
            self.say("זו רק נפיחות קלה מארס חלש - תעבור לבד, חבל על נסיוב")
        elif p.antivenom <= 0:
            self.say("אין נסיוב! קנו חיים (H) או חבשו (F) עד שהארס ייגמר")
        else:
            p.antivenom -= 1
            p.poison, p.poison_dps, p.poison_kind = 0.0, 0.0, None
            self.audio.play("inject")
            self.say(f"הזרקתם נסיוב - ההרעלה נעצרה (נשארו {p.antivenom})")

    def buy_health(self):
        p = self.player
        self.audio.play("deny" if p.points < HEAL_COST or p.hp >= PLAYER_MAX_HP else "heal")
        if p.points < HEAL_COST:
            self.say(f"צריך {HEAL_COST} נקודות כדי לקנות חיים")
        elif p.hp >= PLAYER_MAX_HP:
            self.say("החיים כבר במקסימום")
        else:
            p.points -= HEAL_COST
            p.hp = min(PLAYER_MAX_HP, p.hp + HEAL_AMOUNT)
            self.say(f"+{HEAL_AMOUNT} חיים")

    def add_points(self, n):
        self.player.points += n
        self.stage_earned += n
        self.story_event("points")

    def house_interact(self):
        p = self.player
        for key in list(self.items_left):
            if p.pos.distance_to(HOUSE_ITEMS[key]["pos"]) < 60:
                self.items_left.discard(key)
                p.inventory.add(key)
                self.audio.play("pickup")
                if key == "medkit":
                    p.medkit_uses = MEDKIT_USES
                    self.say(f"לקחת ערכת עזרה ראשונה: F = +{MEDKIT_HEAL} חיים ({MEDKIT_USES} שימושים, מתמלא בבית)", 5)
                elif key == "antivenom":
                    p.antivenom = ANTIVENOM_DOSES
                    self.say(f"לקחת נסיוב: V = עוצר הרעלה מהכשה ({ANTIVENOM_DOSES} מנות, מתמלא בבית)", 5)
                else:
                    self.say(f"לקחת: {HOUSE_ITEMS[key]['label']}")
                self.story_event("pickup", item=key)
                return
        if p.pos.distance_to(TERRARIUM) < 100:
            self.terrarium_interact()
            return
        if p.pos.distance_to(HOUSE_DOOR) < 70:
            missing = [HOUSE_ITEMS[k]["label"] for k in HOUSE_ITEMS
                       if HOUSE_ITEMS[k]["required"] and k not in p.inventory]
            if missing:
                self.audio.play("deny")
                self.say(tr("חסר: ") + ", ".join(tr(m) for m in missing))
            else:
                if self.story and not all(q["id"] in self.story.done for q in self.story_quests("home")
                                          if not q["optional"] and q["event"] != "leave"):
                    self.audio.play("deny")
                    self.say("השלימו קודם את המשימות בבית (ברשימה למעלה)")
                    return
                if "book" not in p.inventory:
                    self.say("יוצאים בלי ספר - לא תדעו איזה נחש מצאתם")
                self.story_event("leave")
                self.audio.play("door")
                self.load_world()          # build the stage's world now, so the trip covers the wait
                self.start_travel([("drive_out", 2.0), ("flight", 4.0), ("drive_in", 2.0)], self.start_field)

    def terrarium_interact(self):
        """Design doc: keep a snake as a pet (the doc says aquarium; it's a dry terrarium) - and find what it eats."""
        p = self.player
        if not self.pet:
            if not p.caught_species:
                self.say("הטרריום ריק. תפסו נחש בשטח ותוכלו לגדל אותו כאן")
                return
            self.pet = max(p.caught_species, key=lambda s: s["points"])
            p.caught_species.remove(self.pet)
            self.audio.play("plop")
            self.say(f"{self.pet['name']} עבר לגור בטרריום! עכשיו צריך לגלות מה הוא אוכל", 4)
            return
        name = self.pet["name"]
        if self.pet_fed:
            self.say(f"{name} שבע ומרוצה")
            return
        diet = self.pet["diet"]
        have = bool(p.caught_species) if diet == "snake" else p.food.get(diet, 0) > 0
        if have:
            if diet == "snake":
                p.caught_species.remove(min(p.caught_species, key=lambda s: s["points"]))
            else:
                p.food[diet] -= 1
            self.pet_fed = True
            self.audio.play("feed")
            self.story_event("pet_fed")
            p.points += PET_FEED_POINTS
            self.say(f"{name} אכל {FOOD_NAMES[diet]}! +{PET_FEED_POINTS} נקודות", 4)
        elif "book" in p.inventory:
            self.say(f"לפי הספר, {name} אוכל {FOOD_NAMES[diet]}. תפסו כאלה בשטח", 4)
        else:
            offered = [FOOD_NAMES[k] for k, n in p.food.items() if n > 0]
            if offered:
                self.say(f"{name} לא רוצה {', '.join(offered)}. צריך לגלות מה הוא אוכל", 4)
            else:
                self.say("צריך לגלות מה הנחש אוכל - תפסו בעלי חיים קטנים בשטח", 4)

    def field_key(self, key):
        p = self.player
        if key == pygame.K_n and not self.night:
            self.day_left = 0  # dev shortcut for testing
        if p.constrict > 0 and key in (pygame.K_RETURN, pygame.K_e):
            self.say("הנחש עדיין כרוך על היד - לחצו רווח!")
            return
        if key == pygame.K_RETURN:
            if p.held:
                self.release_held()
            elif self.cave and p.pos.distance_to(self.cave) < 80:
                self.start_boss()
            elif self.friend and not self.friend.joined and p.pos.distance_to(self.friend.pos) < 80:
                self.friend.joined = True
                self.audio.play("friend")
                self.story_event("friend")
                self.say("החבר: היי! אני אבוא איתך ואראה לך איפה יש נחשים", 4)
            else:
                self.try_pickup()
        elif key == pygame.K_e:
            if not p.held:
                self.say("צריך קודם להרים נחש עם Enter")
            elif getattr(p.held, "state", "") == "striking":
                self.say("רגע! הנחש עדיין מנסה להכיש")
            else:
                self.bag_held()
        elif key == pygame.K_SPACE and p.constrict > 0:
            p.constrict_taps += 1
            p.pos += V(random.uniform(-3, 3), random.uniform(-3, 3))
            self.audio.play("tap")
            if p.constrict_taps >= CONSTRICT_TAPS:
                p.constrict = 0.0
                self.audio.play("free")
                p.yell("השתחררתי!")
                self.story_event("constrict_free")
                self.say("פרמתם את הליפופים! עכשיו E לשק")
        elif key == pygame.K_SPACE and p.held and p.held.state == "striking":
            p.held.state = "held"
            self.audio.play("pin")
            self.say("הצמדתם את הראש עם המקל - לא הוכשתם!")
            self.story_event("pin", snake=p.held.sp, obj=p.held)
        elif key == pygame.K_t:
            self.release_trap()

    def release_held(self):
        p = self.player
        h = p.held
        if h.state == "striking":
            return
        h.state = "wander"
        h.pos = p.pos + p.facing * 60
        if isinstance(h, Snake):
            h.trail.reset(h.pos, h.heading)
        p.held = None
        self.audio.play("let_go")
        self.say("שחררתם אותו")

    def pickables(self):
        p = self.player
        return [s for s in self.snakes + self.critters if s is not p.held and s.state != "held"]

    def nearest_pickable(self, rng=PICKUP_RANGE):
        p = self.player
        near = [s for s in self.pickables() if s.pos.distance_to(p.pos) < rng]
        return min(near, key=lambda s: s.pos.distance_to(p.pos)) if near else None

    def try_pickup(self):
        p = self.player
        s = self.nearest_pickable()
        if not s:
            self.say("אין נחש קרוב")
            return
        p.held = s
        if isinstance(s, Critter):                 # animals are only heard once they're caught
            self.audio.play("croak" if s.look.get("frog") else "squeak")
            s.state = "held"
            self.say(f"תפסתם {s.look['name']}! E - לשק")
        elif random.random() < BITE_ATTEMPT_CHANCE:
            s.state, s.strike_timer = "striking", STRIKE_WINDOW * (STORY_ASSIST["strike"] if self.story else 1)
            self.audio.play("snake_angry")
            self.say("הנחש מנסה להכיש! מהר - רווח!", 1.5)
        else:
            s.state = "held"
            self.audio.play("snake_calm")
            self.say("מזל! הנחש רגוע ולא מנסה להכיש")

    def bag_held(self):
        p = self.player
        h = p.held
        p.held = None
        if isinstance(h, Critter):
            self.audio.play("bag")
            self.critters.remove(h)
            food = h.look["food"]
            p.food[food] = p.food.get(food, 0) + 1
            p.animals.append(h.look["name"])
            self.add_points(h.look["points"])
            self.story_event("bag", critter=h.look)
            self.say(f"{h.look['name']} בשק! +{h.look['points']} (אפשר להאכיל בו נחש בטרריום)")
        else:
            self.snakes.remove(h)
            gained = h.sp["points"] + (BONUS_POINTS if h.bonus else 0)
            self.audio.play("bonus" if h.bonus else "bag_rare" if h.sp["points"] >= 10 else "bag")
            self.add_points(gained)
            book = "book" in p.inventory
            name = h.sp["name"] if book else "נחש לא מזוהה"
            p.caught.append(h.sp["name"])
            p.caught_species.append(h.sp)
            extra = {"eggs": " + בונוס ביצים!", "mating": " + בונוס זוג מזדווג!",
                     "eating": " + בונוס טורף!"}.get(h.bonus, "")
            diet = f" ({BITES[h.sp['bite']]['label']}, אוכל {FOOD_NAMES[h.sp['diet']]})" if book else ""
            self.say(tr(f"{name} בשק! +{gained}") + tr(extra) + tr(diet), 4 if h.bonus else 3)
            if self.story:
                self.story.species.setdefault(self.stage_i, set()).add(h.sp["name"])
                if h.bonus:
                    self.story_once("bonus", STORY_TRIGGERS["bonus"])
            self.story_event("bag", snake=h.sp)
        self.check_goal()

    def check_goal(self):
        if self.goal_done or self.state != "field":
            return
        if self.story:
            if not self.story_ready():
                if self.stage_earned >= TARGET_POINTS:
                    self.story_once(f"nag{self.stage_i}", [("mentor", "יש לכם 100 נקודות - עכשיו השלימו את שאר "
                                                                      "המשימות ברשימה, ואז נמשיך.")])
                return
        elif self.stage_earned < TARGET_POINTS:
            return
        self.goal_done = True
        if self.story and self.stage["boss"]:
            self.talk(self.story_chapter()["boss_open"])
        elif self.story:
            self.talk(self.story_chapter()["end"])
        if self.stage["boss"]:
            self.cave = V(WORLD_W - 260, WORLD_H - 240)
            self.bg = self.base_bg.copy()
            mother = self.stage["boss"] == "mother"
            draw_cave(self.bg, self.cave - (0, 26), (124, 108, 92) if mother else (168, 108, 82))
            self.audio.play("cave")
            self.say("100 נקודות! נפתחה מערה - עקבו אחרי החץ" if mother
                     else "100 נקודות! השור הגדול מחכה בקניון - עקבו אחרי החץ", 6)
        else:
            self.state = "clear"

    def release_trap(self):
        p = self.player
        near = [t for t in self.traps if t.animal and t.pos.distance_to(p.pos) < 60]
        if not near:
            self.say("אין חיה במלכודת קרובה")
            return
        t = near[0]
        a = TRAP_ANIMALS[t.animal]
        self.runners.append([t.animal, V(t.pos), V(1, 0).rotate(random.uniform(0, 360)), 0.0])
        t.animal = None
        self.alert = None
        self.audio.play("unlock")
        self.add_points(a["points"])
        self.say(f"שחררתם את ה{a['name']} מהמלכודת! +{a['points']}")
        self.story_event("trap_free")
        self.check_goal()

    def hook_attack(self):
        p = self.player
        if p.attack_cd > 0:
            return
        p.attack_cd, p.swing = 0.35, 0.15
        cue = "swing"
        for e in [self.boss] + self.babies:
            v = e.pos - p.pos
            big = e is self.boss
            reach = (115 if isinstance(e, Bull) else 95) if big else 75
            if 0 < v.length() < reach and abs((p.facing.angle_to(v) + 180) % 360 - 180) < 55:
                e.hp -= HOOK_DAMAGE
                e.pos += v.normalize() * (10 if big else 35)
                if big:
                    e.flash = 0.12
                    cue = "boss_hit"
                elif cue != "boss_hit":
                    cue = "squish" if e.hp <= 0 else "hit"
        self.audio.play(cue)
        self.babies = [b for b in self.babies if b.hp > 0]

    # --------------------------------------------------------------- update
    def update(self, dt):
        self.time += dt
        self.msg_timer = max(0, self.msg_timer - dt)
        self.update_audio(dt)
        if self.menu_open or self.confirm_quit:      # the settings menu pauses the game
            return
        p = self.player
        if self.dialog:
            self.dialog_chars += dt * 55       # typewriter
            return
        if self.state == "guide":
            return
        if self.state in ("title", "name"):
            for sn in self.title_snakes:
                sn.update(dt, self.title_area)
        elif self.state == "house":
            p.move(dt, HOUSE_BOUNDS, HOUSE_CIRCLES, HOUSE_RECTS, HOUSE_RADIUS)
            self.steer(dt, p.pos - V(0, 40))                      # aim from chest height
        elif self.state == "travel":
            self.timer -= dt
            if self.timer <= 0:
                self.phase_i += 1
                if self.phase_i < len(self.phases):
                    self.timer = self.phases[self.phase_i][1]
                else:
                    self.after_travel()
        elif self.state == "field":
            self.update_field(dt)
        elif self.state == "cage":
            self.timer -= dt
            if self.timer <= 0:
                self.state = "field"
                p.pos = V(300, 300)
                self.say(f"שוחררתם מהכלוב. -{CAGE_PENALTY} נקודות. היזהרו מהציידים!", 4)
        elif self.state == "boss":
            p.move(dt, self.arena)
            self.steer(dt, p.pos)
            hp0, bs0 = p.hp, self.boss.state
            self.boss.update(dt, p, self.arena)
            for b in self.babies:
                b.update(dt, p)
            if p.hp < hp0:
                self.audio.play("hurt_big" if hp0 - p.hp >= BOSS_HIT else "hurt")
            if self.boss.state != bs0:
                cue = {"charge": "charge", "stunned": "dizzy", "lunge": "lunge"}.get(self.boss.state)
                if cue:
                    self.audio.play(cue)
                if self.boss.state == "stunned":
                    self.audio.play("hit")              # the bull rams the canyon wall
            if self.boss.hp <= 0:
                self.state = "won" if self.stage_i == len(STAGES) - 1 else "clear"
                if self.story:
                    self.talk(self.story_chapter()["end"])
        if p.hp <= 0 and self.state not in ("dead", "won", "clear"):
            self.state = "dead"

    def update_field(self, dt):
        p = self.player
        p.move(dt, self.world, self.obstacles)
        while p.stride >= 26:                       # boot prints
            p.stride -= 26
            side = 1 if len(self.prints) % 2 else -1
            d = p.move_dir
            self.prints.append((p.pos + V(-d.y, d.x) * (6 * side), V(d)))
        self.cam = self.camera()
        self.steer(dt, p.pos - self.cam)
        for t in self.traps:                         # design doc: watch the floor
            if not t.closed and t.pos.distance_to(p.pos) < 16:
                t.closed = True
                self.audio.play("trap")
                p.hurt(TRAP_DAMAGE)
                p.stuck = 1.2
                self.story_once("trap_step", STORY_TRIGGERS["trap_step"])
                self.say(f"דרכתם על מלכודת! -{TRAP_DAMAGE} חיים. הסתכלו על הרצפה", 3)
        for r in self.runners:
            r[1] += r[2] * 260 * dt
            r[3] += dt
        self.runners = [r for r in self.runners if r[3] < 2.5]
        if self.friend:
            self.friend.update(dt, p, self.snakes, self.obstacles)
        if not self.night:
            self.day_left -= dt
            if self.day_left <= 0:
                self.night = True
                self.audio.play("night")
                for _ in range(10):
                    self.spawn_snake()
                for _ in range(4):
                    self.spawn_critter()
                self.say("לילה! הנחשים יצאו. חפשו עם הפנס (העכבר)", 5)
                if self.story:
                    self.story_once(f"night{self.stage_i}", self.story_chapter()["night"])
                self.story_event("night")
            return
        if len(self.snakes) + self.hidden_count() < MAX_SNAKES and random.random() < dt * 0.4:
            self.spawn_snake()
        if len(self.critters) < MAX_CRITTERS and random.random() < dt * 0.25:
            self.spawn_critter()
        for s in self.snakes:
            s.update(dt, self.world)
        for c in self.critters:
            to = c.pos - p.pos
            in_beam = 1 < to.length() < 400 and abs((p.facing.angle_to(to) + 180) % 360 - 180) < 25
            c.update(dt, p, self.world, self.obstacles, in_beam)     # dazzled animals flee slower
        if p.held:
            h = p.held
            h.pos = p.pos + p.facing * (30 if isinstance(h, Snake) else 22)
            h.heading = math.atan2(p.facing.y, p.facing.x)
            if h.state == "striking":
                h.strike_timer -= dt
                if h.strike_timer <= 0:
                    h.state = "held"
                    self.apply_bite(h)
        self.update_ambush(dt)
        self.update_hunters(dt)

    def apply_bite(self, snake):
        """Each kind of snake hurts you differently - and the character reacts differently."""
        p = self.player
        sp = snake.sp
        kind = sp["bite"]
        name = sp["name"] if "book" in p.inventory else "הנחש"
        dmg = BITES[kind]["dmg"] or sp["venom"]
        if kind == "neuro":
            dmg = int(sp["venom"] * 0.7)          # little local pain - the danger is what comes next
        if self.story:
            dmg = max(1, round(dmg * STORY_ASSIST["damage"]))
            self.story_once("bite_" + kind, STORY_TRIGGERS["bite_" + kind])
        p.hurt(dmg)
        p.pos -= p.facing * 10                    # flinch back
        self.audio.play({"constrict": "squeeze", "hemo": "bite_hard", "neuro": "bite_hard"}.get(kind, "bite"))
        cure = "V לנסיוב!" if p.antivenom else "אין נסיוב - חבשו (F) או קנו חיים (H)"
        if kind == "harmless":
            p.yell("איי! סתם שריטה")
            self.say(f"{name} נשך: -{dmg}. לא ארסי - רק שריטה. E לשק")
        elif kind == "constrict":
            p.constrict, p.constrict_taps, p.constrict_color = CONSTRICT_SECONDS, 0, sp["color"]
            p.yell("הוא מתכרך עליי!")
            self.say(f"{name} מתכרך על היד ולוחץ! לחצו רווח שוב ושוב כדי להשתחרר", 3)
        elif kind == "mild":
            p.poison_by(sp["venom"], "mild")
            p.yell("אוי, היד מתנפחת")
            self.say(f"{name}: ארס חלש -{dmg}. נפיחות קלה שתעבור לבד. E לשק", 4)
        elif kind == "hemo":
            p.poison_by(sp["venom"], "hemo")
            p.yell("אאאה! זה שורף!")
            self.say(f"הכשה ארסית -{dmg}! ארס דם: נפיחות, צליעה והרעלה. {cure}", 4)
        else:
            p.poison_by(sp["venom"], "neuro")
            p.yell("הראש... מסתובב...")
            self.say(f"הכשה מסוכנת! ארס עצבי: הראייה מיטשטשת והחיים יורדים מהר. {cure}", 5)

    def update_ambush(self, dt):
        """Stage 2+: tree snakes drop onto you from the canopy and strike straight away."""
        p = self.player
        self.ambush_cd = max(0.0, self.ambush_cd - dt)
        if p.held or self.ambush_cd > 0:
            return
        for t in self.trees:
            if t["hidden"] and p.pos.distance_to(t["pos"]) < t["canopy"] * 0.6:
                s = Snake(t["hidden"], p.pos + p.facing * 30, bonus_ok=False)
                t["hidden"] = None
                s.state, s.strike_timer = "striking", (STRIKE_WINDOW + 0.25) * (
                    STORY_ASSIST["strike"] if self.story else 1)
                s.ambushed = True
                self.snakes.append(s)
                p.held = s
                self.ambush_cd = 3.0
                self.audio.play("snake_angry")
                self.say("נחש קפץ עליכם מהעץ! מהר - רווח!", 2)
                return

    def update_hunters(self, dt):
        """Stage 3: an animal in a trap draws the hunters. Free it (T) before they arrive."""
        p = self.player
        if self.traps and not self.alert:
            for t in self.traps:
                if t.animal and t.pos.distance_to(p.pos) < 190:
                    self.alert = dict(trap=t, t=HUNTER_TIME,
                                      dirs=[V(1, 0).rotate(random.uniform(0, 360)) for _ in range(2)])
                    self.story_once("hunters", STORY_TRIGGERS["hunters"])
                    self.audio.play("horn")
                    self.say(f"ציידים שמעו את המלכודת! שחררו את ה{TRAP_ANIMALS[t.animal]['name']} מהר - T", 3)
                    break
        if self.alert:
            self.alert["t"] -= dt
            if self.alert["t"] <= 0:
                self.alert = None
                if p.held:
                    self.release_held()
                p.points = max(0, p.points - CAGE_PENALTY)
                self.state, self.timer = "cage", CAGE_SECONDS

    def hunters(self):
        if not self.alert:
            return []
        p = self.player
        k = self.alert["t"] / HUNTER_TIME
        return [p.pos + d * (70 + 560 * k) for d in self.alert["dirs"]]

    # ------------------------------------------------------------ sound menu
    def open_menu(self):
        self.menu_open, self.menu_i = True, 0
        self.audio.play("ui_select")

    def close_menu(self):
        self.menu_open = False
        self.audio.save()
        self.audio.play("ui_move")

    def menu_key(self, key):
        """Esc menu: up/down picks a row, left/right moves a slider, Enter runs the row."""
        n = len(SOUND_MENU)
        item = SOUND_MENU[self.menu_i][0]
        a = self.audio
        if key == pygame.K_ESCAPE or (key == pygame.K_RETURN and item == "resume"):
            self.close_menu()
        elif key in (pygame.K_UP, pygame.K_w):
            self.menu_i = (self.menu_i - 1) % n
            a.play("ui_move")
        elif key in (pygame.K_DOWN, pygame.K_s):
            self.menu_i = (self.menu_i + 1) % n
            a.play("ui_move")
        elif key == pygame.K_m:
            a.toggle()
            a.play("ui_move")
        elif item in SLIDERS and key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_a, pygame.K_d):
            a.adjust(item, VOLUME_STEP if key in (pygame.K_RIGHT, pygame.K_d) else -VOLUME_STEP)
            a.play("pickup" if item in ("master", "sfx") else "ui_move")       # hear the new effects level
        elif item == "voices" and key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_a, pygame.K_d,
                                          pygame.K_RETURN, pygame.K_SPACE):
            a.settings["voices"] = not a.settings["voices"]
            a.play("talk_mentor" if a.settings["voices"] else "ui_move")
        elif item == "lang" and key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_a, pygame.K_d,
                                         pygame.K_RETURN, pygame.K_SPACE):
            self.toggle_lang()
        elif item == "quit" and key == pygame.K_RETURN:
            self.ask_quit()

    def ask_quit(self):
        self.confirm_quit = True
        self.audio.play("ui_select")

    def quit_game(self):
        self.audio.save()
        pygame.event.post(pygame.event.Event(pygame.QUIT))

    def apply_lang(self):
        set_lang(self.audio.settings.get("lang", "he"))
        for cached in (_text, _text_shadow, text_outlined):   # rendered text is cached: drop the old language
            cached.cache_clear()

    def toggle_lang(self):
        self.audio.settings["lang"] = "en" if self.audio.settings.get("lang", "he") == "he" else "he"
        self.apply_lang()
        self.audio.save()
        self.audio.play("ui_select")

    def draw_confirm(self):
        s = self.screen
        dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 120))
        s.blit(dim, (0, 0))
        box = pygame.Rect(0, 0, 420, 150)
        box.center = (WIDTH / 2, HEIGHT / 2)
        pygame.draw.rect(s, (26, 22, 20), box, border_radius=18)
        pygame.draw.rect(s, GOLD, box, 2, border_radius=18)
        blit_center(s, text_outlined("לצאת מהמשחק?", T_MSG + 4, GOLD), (box.centerx, box.top + 52))
        blit_center(s, text_outlined("Enter - כן · Esc - לא", T_LABEL, WHITE), (box.centerx, box.top + 104))

    def draw_menu(self):
        s = self.screen
        dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 150))
        s.blit(dim, (0, 0))
        box = pygame.Rect(0, 0, 560, 517)
        box.center = (WIDTH / 2, HEIGHT / 2)
        pygame.draw.rect(s, (26, 22, 20), box, border_radius=18)        # solid: no flashlight glow through it
        pygame.draw.rect(s, (110, 92, 66), box, 2, border_radius=18)
        blit_center(s, text_outlined("הגדרות", T_MSG + 4, GOLD), (box.centerx, box.top + 34))
        st = self.audio.settings
        if not self.audio.ok:
            blit_center(s, text_outlined("לא נמצא התקן שמע", T_HINT, (240, 150, 130)), (box.centerx, box.top + 62))
        elif st["muted"]:
            blit_center(s, text_outlined("הצלילים מושתקים - M להפעלה", T_HINT, (240, 150, 130)),
                        (box.centerx, box.top + 62))
        for i, (key, label) in enumerate(SOUND_MENU):
            y = box.top + 92 + i * 47 + (14 if key in ("resume", "quit") else 0)
            row = pygame.Rect(box.left + 24, y, box.w - 48, 38)
            on = i == self.menu_i
            if on:
                pygame.draw.rect(s, (92, 70, 40), row, border_radius=10)
                pygame.draw.rect(s, GOLD, row, 2, border_radius=10)
            col = WHITE if on else (215, 210, 200)
            if key in ("resume", "quit"):
                blit_center(s, text_outlined(label, T_LABEL + 1, col), row.center)
                continue
            img = fit_outlined(label, T_LABEL, col, row.right - 14 - (row.left + 290))
            s.blit(img, img.get_rect(midright=(row.right - 14, row.centery)))
            gauge = pygame.Rect(row.left + 70, row.centery - 8, 200, 16)
            if key in SLIDERS:
                v = st[key]
                bar(s, gauge, v, (120, 190, 110) if not st["muted"] else (120, 120, 120))
                pct = text_outlined(f"{round(v * 100)}%", T_HINT, col)
                s.blit(pct, pct.get_rect(midright=(gauge.left - 10, row.centery)))
            elif key == "lang":
                blit_center(s, text_outlined("עברית" if rtl() else "English", T_LABEL, GOLD), gauge.center)
            else:
                txt = "פועל" if st[key] else "כבוי"
                blit_center(s, text_outlined(txt, T_LABEL, (150, 220, 140) if st[key] else (230, 150, 130)),
                            gauge.center)
        blit_center(s, text_outlined("↑↓ בחירה · ←→ שינוי · Enter אישור · M השתקה · Esc חזרה", T_HINT,
                                     (210, 210, 210)), (box.centerx, box.bottom - 22))

    def soundscape(self):
        """(music track, ambient scene, music level) for what's on screen now."""
        here = self.guide_prev if self.state == "guide" else self.state
        if here in ("name", "title"):
            return "title", None, 1.0
        if here == "house":
            return "house", None, 1.0
        if here == "travel":
            phase = self.phases[min(self.phase_i, len(self.phases) - 1)][0]
            return "travel", "flight" if "flight" in phase else "drive", 0.8
        if here in ("field", "cage"):
            biome = "desert" if self.stage["biome"] == "desert" else "forest"
            return f"stage{self.stage_i}", f"{biome}_{'night' if self.night else 'day'}", 0.7 if self.night else 1.0
        if here == "boss":
            return "boss", None, 1.0
        return None, None, 1.0                        # clear / won / dead: their jingle plays instead

    def update_audio(self, dt):
        st = self.state
        if st != self.prev_state:
            if st in ("clear", "won", "dead"):
                self.audio.jingle(st)
            elif st == "cage":
                self.audio.play("cage")
            self.prev_state = st
        if self.dialog and self.audio.settings["voices"]:     # typewriter voice: a soft blip every few letters
            speaker, text = self.dialog[0]
            i = int(self.dialog_chars // 4)
            if i != self.blip_i and self.dialog_chars < len(text):
                self.audio.play("talk_" + speaker if speaker in ("mentor", "friend") else "talk_you")
            self.blip_i = i
        else:
            self.blip_i = -1
        self.audio.update(dt, *self.soundscape())

    def steer(self, dt, screen_pos):
        """Face the mouse cursor while the mouse is being used; otherwise turn toward where you walk."""
        p = self.player
        if self.time - self.mouse_t < MOUSE_HOLD:
            p.aim_at(screen_pos, pygame.mouse.get_pos())
        elif p.moving > 0.2 and p.move_dir.length_squared() > 0.5:
            turn = (p.facing.angle_to(p.move_dir) + 180) % 360 - 180
            p.facing = p.facing.rotate(clamp(turn, -900 * dt, 900 * dt))      # quick but smooth turn

    def camera(self):
        c = self.player.pos - (WIDTH / 2, HEIGHT / 2)
        return V(max(0, min(WORLD_W - WIDTH, c.x)), max(0, min(WORLD_H - HEIGHT, c.y)))

    # ----------------------------------------------------------------- draw
    def draw(self):
        s = self.screen
        {"title": self.draw_title, "name": self.draw_name, "guide": self.draw_guide, "house": self.draw_house, "travel": self.draw_travel, "field": self.draw_field, "cage": self.draw_cage,
         "boss": self.draw_boss, "clear": self.draw_clear, "dead": self.draw_end, "won": self.draw_end}[self.state]()
        s.blit(self.vignette, (0, 0))
        if self.state in ("house", "field", "boss"):
            self.draw_hud()
        if self.msg_timer > 0 and not self.dialog and self.state not in (
                "dead", "won", "clear", "cage", "travel", "title", "name", "guide"):
            self.draw_toast()
        if self.dialog:
            self.draw_dialog()
        if self.menu_open:
            self.draw_menu()
        if self.confirm_quit:
            self.draw_confirm()
        pygame.display.flip()

    def draw_lighting(self, origin, facing, ambient, alpha, extra=()):
        """Darkness overlay with the flashlight cone (and any extra lights) cut out of it."""
        d = self.darkness
        d.fill((*ambient, alpha))
        beam = pygame.transform.rotate(self.beam, -math.degrees(math.atan2(facing.y, facing.x)))
        br = beam.get_rect(center=(int(origin.x), int(origin.y)))
        d.blit(beam, br, special_flags=pygame.BLEND_RGBA_SUB)
        blit_center(d, self.halo, origin, pygame.BLEND_RGBA_SUB)
        for light, pos in extra:
            blit_center(d, light, pos, pygame.BLEND_RGBA_SUB)
        self.screen.blit(d, (0, 0))
        self.screen.blit(beam, br, special_flags=pygame.BLEND_RGB_ADD)

    def guide_photo(self, sp, size):
        """Real photo (Wikimedia Commons) cropped to fill size, or None if it wasn't downloaded."""
        title = GUIDE[sp["name"]][0]
        key = (title, size)
        if key not in self.guide_photos:
            img = None
            cred = self.guide_credits.get(title)
            if cred:
                try:
                    raw = pygame.image.load(os.path.join(GUIDE_DIR, cred["file"])).convert()
                    k = max(size[0] / raw.get_width(), size[1] / raw.get_height())
                    big = pygame.transform.smoothscale(raw, (math.ceil(raw.get_width() * k),
                                                             math.ceil(raw.get_height() * k)))
                    r = pygame.Rect(0, 0, *size)
                    r.center = big.get_rect().center
                    img = big.subsurface(r).copy()
                except (pygame.error, OSError, ValueError):
                    img = None
            self.guide_photos[key] = img
        return self.guide_photos[key]

    def draw_guide(self):
        """The snake guide book: one open spread per species - photo, danger, diet, feeding, a real fact."""
        s = self.screen
        {"house": self.draw_house, "field": self.draw_field}[self.guide_prev]()
        gfx.box(s, s.get_rect(), (8, 6, 10, 175))
        sp = self.guide_list[self.guide_i]
        stage_i = next(i for i, st in enumerate(STAGES) if sp in st["species"])
        title, length, wild, fact = GUIDE[sp["name"]]
        ink, ink_soft, accent = (52, 36, 24), (104, 80, 56), (126, 70, 30)

        book = pygame.Rect(56, 58, 988, 594)
        blit_center(s, soft_blob(book.w, book.h, 160), V(book.center) + (10, 14))
        pygame.draw.rect(s, (22, 54, 40), book.inflate(18, 18), border_radius=16)        # leather cover
        pygame.draw.rect(s, (36, 86, 64), book.inflate(10, 10), border_radius=14)
        pygame.draw.rect(s, (196, 160, 80), book.inflate(4, 4), 2, border_radius=12)
        for i, st in enumerate(STAGES):                                                  # stage tabs
            tab = pygame.Rect(0, 0, 150, 30)
            tab.bottomright = (book.right - 20 - i * 158, book.top - 6)
            on = i == stage_i
            col = {"desert": (196, 150, 90), "forest": (70, 120, 64)}[st["biome"]]
            pygame.draw.rect(s, col if on else shade(col, 0.55), tab.inflate(0, 8 if on else 0).move(0, 4 if on else 0),
                             border_top_left_radius=8, border_top_right_radius=8)
            blit_center(s, text_outlined(f"{i + 1} {st['continent']}", T_HINT, WHITE if on else (200, 200, 200)),
                        tab.center)
        left = pygame.Rect(book.left, book.top, book.w // 2, book.h)
        right = pygame.Rect(book.centerx, book.top, book.w // 2, book.h)
        for page, spine_left in ((left, False), (right, True)):
            pygame.draw.rect(s, (240, 230, 204), page)
            for i in range(26):                                                          # curve into the spine
                x = page.left + i if spine_left else page.right - 1 - i
                gfx.vline(s, x, page.top, page.bottom - 1, (90, 66, 40, int(70 * (1 - i / 26) ** 2)))
        pygame.draw.line(s, (150, 124, 90), (book.centerx, book.top), (book.centerx, book.bottom), 2)

        def para(text, rect, size=T_LABEL, color=ink, gap=4):
            """Right-aligned, word-wrapped Hebrew paragraph. Returns the y after the last line."""
            words, lines, cur = tr(text).split(), [], ""
            for w in words:
                trial = (cur + " " + w).strip()
                if font(size).size(heb(trial))[0] > rect.w and cur:
                    lines.append(cur)
                    cur = w
                else:
                    cur = trial
            if cur:
                lines.append(cur)
            y = rect.top
            for line in lines:
                img = _text(line, size, color)
                s.blit(img, img.get_rect(topright=(rect.right, y)) if rtl() else img.get_rect(topleft=(rect.left, y)))
                y += img.get_height() + gap
            return y

        # ---- right page (first page in a Hebrew book): name, photo, quick facts
        x0, x1 = right.left + 40, right.right - 30
        name_img = _text(sp["name"], T_TITLE - 4, ink)
        s.blit(name_img, name_img.get_rect(topright=(x1, right.top + 20)))
        latin = pygame.font.SysFont("georgia,times,serif", 19, italic=True).render(title, True, ink_soft)
        s.blit(latin, latin.get_rect(topright=(x1, right.top + 66)))
        frame = pygame.Rect(x0, right.top + 98, x1 - x0, 252)
        blit_center(s, soft_blob(frame.w, frame.h, 110), V(frame.center) + (4, 6))
        pygame.draw.rect(s, (252, 250, 244), frame.inflate(12, 12))
        photo = self.guide_photo(sp, frame.size)
        if photo:
            s.blit(photo, frame)
        else:                                                   # no photo downloaded: draw the species
            s.blit(vertical_gradient(frame.w, frame.h, [(0, (214, 186, 140)), (1, (170, 140, 98))]), frame)
            pose = SnakePose(wave_spine(V(frame.right - 60, frame.centery), math.pi, frame.w - 110, 36, 0.5,
                                        sp["width"] * 1.6, 2, 0.45), sp["width"] * 2.2)
            pose.draw(s, sp, 0.2)
        pygame.draw.rect(s, (120, 100, 76), frame, 1)
        cred = self.guide_credits.get(title)
        if cred:
            artist = " ".join(cred["artist"].split())[:42]
            credit = f"Photo: {artist} · {cred['license']} · Wikimedia Commons"
            img = pygame.font.SysFont("arial", 12).render(credit, True, ink_soft)
            s.blit(img, img.get_rect(topright=(x1, frame.bottom + 9)))
        rows = [("יבשת", f"{STAGES[stage_i]['title']}"), ("אורך", length),
                ("נדירות", tr(f"{sp['points']} נקודות") + (tr(" - הנחש הנדיר בעולם!") if sp["points"] >= 100 else "")),
                ("חי", "על עצים ושיחים" if sp["arboreal"] else "על הקרקע")]
        y = frame.bottom + 34
        for label, value in rows:
            lab = _text(label + ":", T_LABEL, accent)
            if rtl():
                s.blit(lab, lab.get_rect(topright=(x1, y)))
            val = _text(value, T_LABEL, ink)
            if rtl():
                s.blit(val, val.get_rect(topright=(x1 - lab.get_width() - 10, y)))
            else:                                         # English: "Length: up to 50 cm", label first
                s.blit(lab, lab.get_rect(topleft=(x0, y)))
                s.blit(val, val.get_rect(topleft=(x0 + lab.get_width() + 10, y)))
            y += 30
        caught = self.player.caught.count(sp["name"])
        stamp = pygame.Rect(0, 0, 150, 40)
        stamp.bottomleft = (x0, right.bottom - 22)
        stamp_col = (40, 120, 60) if caught else (150, 120, 96)
        pygame.draw.rect(s, stamp_col, stamp, 3, border_radius=8)
        txt = f"נתפס ×{caught}" if caught else "עוד לא נתפס"
        blit_center(s, _text(txt, T_LABEL, stamp_col), stamp.center)

        # ---- left page: danger, wild diet, how to feed it, did you know
        col = pygame.Rect(left.left + 34, left.top + 26, left.w - 74, left.h)
        bite = sp["bite"]
        danger_col = {"harmless": (60, 130, 70), "constrict": (70, 110, 150), "mild": (190, 140, 40),
                      "hemo": (190, 60, 46), "neuro": (120, 70, 170)}[bite]
        y = col.top

        def heading(text, y):
            img = _text(text, T_MSG, accent)
            s.blit(img, img.get_rect(topright=(col.right, y)))
            pygame.draw.line(s, (200, 176, 136), (col.left, y + img.get_height() + 2), (col.right, y + img.get_height() + 2))
            return y + img.get_height() + 10

        y = heading("סכנה", y)
        badge_img = text_outlined(BITES[bite]["label"], T_LABEL, WHITE)
        badge = badge_img.get_rect(topright=(col.right, y)).inflate(16, 6)
        pygame.draw.rect(s, danger_col, badge, border_radius=8)
        s.blit(badge_img, badge_img.get_rect(center=badge.center))
        y = para(BITE_INFO[bite], pygame.Rect(col.left, badge.bottom + 8, col.w, 0)) + 14
        y = heading("מה הוא אוכל בטבע", y)
        y = para(wild + ".", pygame.Rect(col.left, y, col.w, 0)) + 14
        y = heading("איך מאכילים אותו", y)
        feed = tr(FEEDING[sp["diet"]])
        if bite in ("hemo", "neuro"):
            feed += tr(" נחש ארסי: מטפלים בו רק עם מקל נחשים, ולעולם לא ביד.")
        y = para(feed, pygame.Rect(col.left, y, col.w, 0))
        y = para(f"במשחק: תפסו {FOOD_NAMES[sp['diet']]} ושימו בשק, ואז האכילו אותו בטרריום בבית.",
                 pygame.Rect(col.left, y + 4, col.w, 0), T_HINT + 1, ink_soft) + 14
        y = heading("הידעתם?", y)
        para(fact, pygame.Rect(col.left, y, col.w, 0))

        page_txt = _text(f"{self.guide_i + 1} / {len(self.guide_list)}", T_HINT, ink_soft)
        s.blit(page_txt, page_txt.get_rect(midbottom=(book.centerx, book.bottom - 10)))
        nav = text_outlined("חץ שמאלה: הדף הבא · חץ ימינה: הדף הקודם · מקשים 1-4: יבשת · B: סגירה", T_HINT,
                            (230, 230, 230))
        blit_center(s, nav, (WIDTH / 2, book.bottom + 22))

    def handle_text(self, text):
        """Typed characters (pygame TEXTINPUT, so Hebrew keyboards work too) - only used by the name screen."""
        if self.state == "name" and not self.menu_open and not self.confirm_quit:
            text = "".join(ch for ch in text if ch.isprintable())
            before = self.player_name
            self.player_name = (self.player_name + text).lstrip()[:NAME_MAX]
            if self.player_name != before:
                self.audio.play("type")

    def draw_dialog(self):
        """Conversation box: speaker portrait (3/4 figure, close-up), name, typewriter text."""
        s = self.screen
        speaker, text = self.dialog[0]
        who = SPEAKERS[speaker]
        box = pygame.Rect(40, HEIGHT - 186, WIDTH - 80, 170)
        panel(s, box, 255, 16)
        portrait = pygame.Rect(box.right - 156, box.top + 14, 140, 142)
        pygame.draw.rect(s, (30, 26, 22), portrait.inflate(6, 6), border_radius=14)
        s.blit(vertical_gradient(portrait.w, portrait.h, [(0, (150, 190, 214)), (1, (226, 206, 160))]), portrait)
        s.set_clip(portrait)
        draw_person(s, (portrait.centerx, portrait.bottom + 64), V(0, 1), 0, 0, scale=2.6,
                    hook=speaker != "mentor", **who["look"])
        s.set_clip(None)
        pygame.draw.rect(s, (196, 160, 80), portrait.inflate(6, 6), 2, border_radius=14)
        if speaker == "mentor" and self.state in ("field", "boss", "clear", "won"):   # she's on the phone
            ph = pygame.Rect(portrait.left + 6, portrait.top + 6, 18, 30)
            pygame.draw.rect(s, (30, 30, 34), ph, border_radius=4)
            pygame.draw.rect(s, (120, 200, 230), ph.inflate(-6, -10), border_radius=2)
        name = text_outlined(self.player_name if speaker == "you" and self.player_name else who["name"], T_MSG, GOLD)
        right = portrait.left - 18
        s.blit(name, name.get_rect(topright=(right, box.top + 12)))
        lines = wrap_text(text, T_LABEL + 1, right - (box.left + 24))
        left = int(self.dialog_chars)
        y = box.top + 50
        for line in lines:
            shown = line[:max(0, left)]
            left -= len(line) + 1
            if shown:
                img = _text(shown, T_LABEL + 1, (240, 236, 226))
                s.blit(img, img.get_rect(topright=(right, y)) if rtl() else img.get_rect(topleft=(box.left + 24, y)))
            y += 28
        more = len(self.dialog) - 1
        hint = tr("Enter - המשך") + (f" ({more})" if more else "") + tr(" · Tab - דילוג")
        img = text_outlined(hint, T_HINT, (200, 200, 200))
        s.blit(img, img.get_rect(bottomleft=(box.left + 18, box.bottom - 10)))

    def draw_quests(self, top):
        """Mission log under the stage panel (story mode). Rolled up it shows only the chapter, progress and
        the next mission; Tab rolls the full checklist down (animated) and back up."""
        s = self.screen
        quests = self.story_quests()
        if not quests:
            return
        self.quests_roll += ((1.0 if self.quests_open else 0.0) - self.quests_roll) * 0.25
        done = [q["id"] in self.story.done for q in quests]
        nxt = next((q for q, d in zip(quests, done) if not d and not q["optional"]), None)
        rolled_h, full_h = 58, 36 + 24 * len(quests)
        h = int(lerp(rolled_h, full_h, smoothstep(0, 1, self.quests_roll)))
        r = pygame.Rect(14, top, 300, h)
        panel(s, r, 200)
        head = fit_outlined(f"פרק {self.stage_i + 1}: {self.story_chapter()['title']}", T_HINT, GOLD, r.w - 70)
        s.blit(head, head.get_rect(topright=(r.right - 12, r.top + 6)))
        prog = text_outlined(f"{sum(done)}/{len(quests)}", T_HINT, WHITE)
        s.blit(prog, (r.left + 30, r.top + 6))
        tri_y = r.top + 13                                   # little arrow: down = can open, up = can close
        pts = [(r.left + 12, tri_y - 4), (r.left + 22, tri_y - 4), (r.left + 17, tri_y + 3)] \
            if not self.quests_open else [(r.left + 12, tri_y + 3), (r.left + 22, tri_y + 3), (r.left + 17, tri_y - 4)]
        pygame.draw.polygon(s, GOLD, pts)
        s.set_clip(r.inflate(-2, -4))
        if self.quests_roll < 0.5:                         # rolled up: just the next thing to do
            text = nxt["text"] if nxt else "כל המשימות הושלמו!"
            img = fit_outlined(tr("הבא: ") + tr(text), T_HINT, WHITE if nxt else (120, 220, 130), r.w - 24)
            s.blit(img, img.get_rect(topright=(r.right - 12, r.top + 32)))
        else:
            for i, (q, d) in enumerate(zip(quests, done)):
                y = r.top + 32 + i * 24
                cb = pygame.Rect(r.right - 26, y + 2, 14, 14)
                pygame.draw.rect(s, (40, 150, 70) if d else (90, 84, 76), cb, 0 if d else 2, border_radius=3)
                if d:
                    pygame.draw.lines(s, WHITE, False, [(cb.left + 3, cb.centery), (cb.centerx - 1, cb.bottom - 3),
                                                       (cb.right - 2, cb.top + 3)], 2)
                col = (150, 150, 150) if d else (GOLD if q["optional"] else WHITE)
                img = fit_outlined(q["text"], T_HINT, col, cb.left - 8 - (r.left + 10))
                s.blit(img, img.get_rect(topright=(cb.left - 8, y)))
        s.set_clip(None)

    def draw_title_backdrop(self):
        """Golden-hour desert with snakes slithering through it (title + name screens)."""
        s = self.screen
        cam = V(560 + math.sin(self.time * 0.05) * 140, 420 + math.cos(self.time * 0.04) * 90)
        s.blit(self.worlds[0][0], -cam)
        poses = [(sn, sn.pose(cam)) for sn in self.title_snakes]
        self.shadow_layer.fill((0, 0, 0, 0))
        for _, pose in poses:
            pose.shadow(self.shadow_layer)
        s.blit(self.shadow_layer, (0, 0))
        for sn, pose in poses:
            pose.draw(s, sn.sp, sn.t, tongue=sn.tongue_out())
        self.tint.fill((255, 196, 150))                       # golden hour
        s.blit(self.tint, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        gfx.box(s, s.get_rect(), (12, 8, 14, 80))

    def draw_logo(self):
        s = self.screen
        # logo: big outlined title with a snake slithering under it
        blit_center(s, radial_gradient(300, (255, 200, 110), 70, 0), (WIDTH / 2, 100))
        logo = text_outlined("נחשים", 112, GOLD)
        blit_center(s, logo, (WIDTH / 2, 92))
        x = WIDTH / 2 + 260 - (self.time * 60) % 40
        pose = SnakePose(wave_spine(V(x, 168), math.pi, 520, 40, self.time, 9, freq=3, k=0.45), 22)
        self.shadow_layer.fill((0, 0, 0, 0))
        pose.shadow(self.shadow_layer)
        s.blit(self.shadow_layer, (0, 0))
        pose.draw(s, SPECIES_ASIA[6], self.time, tongue=(self.time % 2.4) < 0.35)
        blit_center(s, text_outlined("מסע של זואולוג צעיר בארבע יבשות", T_MSG, WHITE), (WIDTH / 2, 205))

    def draw_name(self):
        """Before the game starts: ask the player's name (Professor Alona will call them by it)."""
        s = self.screen
        self.draw_title_backdrop()
        self.draw_logo()
        box = pygame.Rect(WIDTH / 2 - 330, 270, 660, 250)
        panel(s, box, 215, 18)
        blit_center(s, text_outlined("מה השם שלך?", T_TITLE - 6, GOLD), (box.centerx, box.top + 44))
        blit_center(s, text_outlined("פרופסור אלונה תקרא לך בשם הזה במשחק", T_LABEL, (230, 222, 205)),
                    (box.centerx, box.top + 88))
        field = pygame.Rect(0, 0, 440, 60)
        field.center = (box.centerx, box.top + 150)
        pygame.draw.rect(s, (24, 20, 18), field, border_radius=12)
        pygame.draw.rect(s, GOLD, field, 2, border_radius=12)
        img = _text(self.player_name, T_TITLE - 10, WHITE) if self.player_name else None
        w = img.get_width() if img else 0
        if img:
            blit_center(s, img, field.center)
        if (self.time * 2) % 1 < 0.6:                         # blinking caret after the typed text (RTL: on the left)
            x = field.centerx + (-w / 2 - 6 if rtl() else w / 2 + 6) if self.player_name else field.centerx
            pygame.draw.line(s, WHITE, (x, field.top + 14), (x, field.bottom - 14), 2)
        hint = "Enter - המשך" if self.player_name.strip() else "הקלידו את השם שלכם"
        blit_center(s, text_outlined(hint, T_HINT, (200, 200, 200)), (box.centerx, box.bottom - 30))
        blit_center(s, text_outlined("Tab - English" if rtl() else "Tab - עברית", T_HINT, GOLD),
                    (box.centerx, box.bottom + 22))

    def draw_title(self):
        s = self.screen
        self.draw_title_backdrop()
        self.draw_logo()

        box = pygame.Rect(WIDTH / 2 - 400, 236, 800, 330)
        panel(s, box, 205, 18)
        blit_center(s, text_outlined("המטרות במשחק", T_MSG, GOLD), (box.centerx, box.top + 26))
        goals = [
            "למצוא כמה שיותר נחשים - והכי נדירים - ולהפוך לזואולוג המצליח בעולם",
            "4 שלבים: אסיה, אפריקה, אירופה ואמריקה. בכל שלב צוברים 100 נקודות",
            "נקודות לפי נדירות: 1, 2, 10 - ו-100 לנחש הנדיר בעולם. ביצים, זיווג או טריפה = 200",
            "בוסים: אמא הנחשה הגדולה במערה באסיה, והשור הגדול בקניון באמריקה",
            "להיזהר מהכשות: מצמידים את הראש עם רווח. נסיוב ועזרה ראשונה לוקחים מהבית",
            "אפשר לגדל נחש בטרריום בבית - אבל צריך לגלות מה הוא אוכל",
        ]
        for i, g in enumerate(goals):
            y = box.top + 64 + i * 34
            img = text_outlined(g, T_LABEL, WHITE)
            if rtl():
                aa_circle(s, GOLD, (box.right - 30, y + 11), 4)
                s.blit(img, img.get_rect(topright=(box.right - 44, y)))
            else:
                aa_circle(s, GOLD, (box.left + 30, y + 11), 4)
                s.blit(img, (box.left + 44, y))
        cw = 172
        for i, st in enumerate(STAGES):                        # the four stages, in reading order (right to left)
            chip = pygame.Rect(0, 0, cw, 34)
            if rtl():
                chip.topright = (box.right - 30 - i * (cw + 14), box.bottom - 50)
            else:
                chip.topleft = (box.left + 30 + i * (cw + 14), box.bottom - 50)
            col = {"desert": (196, 150, 90), "forest": (70, 120, 64)}[st["biome"]]
            pygame.draw.rect(s, shade(col, 0.6), chip.move(0, 2), border_radius=10)
            pygame.draw.rect(s, col, chip, border_radius=10)
            blit_center(s, text_outlined(f"{i + 1}. {st['title']}", T_HINT, WHITE), chip.center)
        pulse = 0.5 + 0.5 * math.sin(self.time * 4)
        for i, (label, sub) in enumerate(TITLE_BUTTONS):
            btn = pygame.Rect(0, 0, 300 if i < 2 else 200, 54)
            # reading order: Hebrew starts on the right, English on the left
            btn.center = ((820, 500, 230) if rtl() else (280, 600, 870))[i], 606
            on = self.title_choice == i
            pygame.draw.rect(s, (40, 30, 20), btn.move(0, 3), border_radius=14)
            pygame.draw.rect(s, mix((176, 120, 50), (230, 170, 70), pulse) if on else (70, 60, 52), btn,
                             border_radius=14)
            pygame.draw.rect(s, GOLD if on else (120, 110, 100), btn, 2, border_radius=14)
            blit_center(s, text_outlined(f"{i + 1}. {label}", T_LABEL + 2, WHITE), (btn.centerx, btn.top + 17))
            blit_center(s, text_outlined(sub, T_HINT, (240, 230, 210)), (btn.centerx, btn.top + 39))
        controls = "WASD תזוזה · עכבר מבט ופנס · Enter להרים · E לשק · רווח להצמיד · F/V טיפול · H חיים · B ספר · Esc הגדרות"
        blit_center(s, text_outlined(controls, T_HINT, (220, 220, 220)), (WIDTH / 2, 656))
        blit_center(s, text_outlined("חיצים / 1-3 - בחירה · Enter - התחלה · Tab - English", T_HINT, (200, 200, 200)),
                    (WIDTH / 2, 680))

    def draw_house(self):
        s, p = self.screen, self.player
        s.blit(self.house_bg, (0, 0))
        pulse = 0.5 + 0.5 * math.sin(self.time * 4)
        layers = [(y, lambda fn=fn: fn(s)) for y, fn in house_props(self.time, self.pet, self.pet_fed)]
        for key in sorted(self.items_left):
            it = HOUSE_ITEMS[key]
            pos = V(it["pos"])
            glow = (255, 214, 110) if it["required"] else (150, 210, 255)
            blit_center(s, soft_blob(84, 60, 95, glow), pos + (0, 6))
            for k in range(2):           # pulsing ring on the floor around the item
                rr = int(32 + pulse * 5 + k)
                gfx.aaellipse(s, int(pos.x), int(pos.y + 8), rr, int(rr * 0.55), (*glow, int(110 + 110 * pulse)))
            layers.append((pos.y + 12, lambda key=key, pos=pos: draw_item(s, key, pos)))
        layers.append((p.pos.y, lambda: p.draw(s, p.pos, scale=HOUSE_SCALE)))
        for _, fn in sorted(layers, key=lambda e: e[0]):
            fn()
        tag(s, "דלת - לאוטו", T_LABEL, WHITE, (HOUSE_DOOR.x, 596), 140)
        if self.pet:
            label = f"{self.pet['name']} - {'שבע' if self.pet_fed else 'רעב'}"
        else:
            label = "טרריום - ריק"
        tag(s, label, T_HINT, GOLD if p.pos.distance_to(TERRARIUM) < 100 else (220, 220, 220), (710, 198), 140)
        for key in sorted(self.items_left):
            it = HOUSE_ITEMS[key]
            pos = V(it["pos"])
            glow = (255, 214, 110) if it["required"] else (150, 210, 255)
            near = p.pos.distance_to(pos) < 60
            label = tr(it["label"]) + ("" if it["required"] else tr(" (רשות)"))
            tag(s, label, T_LABEL, glow if near else WHITE, pos + (0, 48))

    def draw_travel(self):
        name, dur = self.phases[self.phase_i]
        elapsed = dur - self.timer
        st = self.stage
        if name == "drive_out":
            self.draw_drive("נוסעים לשדה התעופה...", elapsed, None, airport_x=WIDTH + 150 - elapsed * 300)
        elif name == "drive_in":
            self.draw_drive(f"נוסעים {st['place']}...", elapsed, st["drive_tint"], airport_x=520 - elapsed * 300)
        else:
            home, dest = geo(*HOME_GEO), geo(*st["map_pos"])
            if name == "flight_home":
                self.draw_flight(dest, home, elapsed / dur, "טסים הביתה...", "בית")
            else:
                self.draw_flight(home, dest, elapsed / dur, f"טסים ל{st['continent']}...", st["continent"])
        draw_text(self.screen, "Enter - דילוג", T_HINT, (210, 210, 210), (WIDTH - 16, HEIGHT - 26), "topright")

    def drive_scenery(self, tint):
        if tint is None:
            return self.drive_layers, self.ground
        if tint not in self.tinted:
            layers = [(layer if i == 0 else self.tint_copy(layer, tint), speed)
                      for i, (layer, speed) in enumerate(self.drive_layers)]
            self.tinted[tint] = (layers, self.tint_copy(self.ground, tint))
        return self.tinted[tint]

    @staticmethod
    def tint_copy(surf, tint):
        c = surf.copy()
        c.fill(tint, special_flags=pygame.BLEND_RGB_MULT)
        return c

    def draw_drive(self, caption, elapsed, tint=None, airport_x=None):
        s = self.screen
        layers, ground = self.drive_scenery(tint)
        s.blit(self.sky, (0, 0))
        sun = V(WIDTH * 0.7, 318)
        blit_center(s, radial_gradient(200, (255, 190, 110), 140, 0, 1.8), sun)
        aa_circle(s, (255, 236, 190), sun, 34)
        for layer, speed in layers:
            x = -(elapsed * speed) % WIDTH
            s.blit(layer, (x - WIDTH, 0))
            s.blit(layer, (x, 0))
        if airport_x is not None and -400 < airport_x < WIDTH + 100:
            self.draw_airport(airport_x)
        poles = [(x0 - elapsed * 700) % (WIDTH + 400) - 200 for x0 in range(0, WIDTH + 400, 400)]
        for x in sorted(poles):
            pygame.draw.line(s, (70, 50, 40), (x, 432), (x, 318), 4)
            pygame.draw.line(s, (70, 50, 40), (x - 16, 326), (x + 16, 326), 3)
        for x in sorted(poles):
            for dy in (-16, 16):
                pts = [(x + dy + k * 40, 327 + math.sin(math.pi * k / 10) * 14) for k in range(11)]
                pygame.draw.aalines(s, (60, 44, 40), False, pts)
        x = -(elapsed * 900) % WIDTH
        s.blit(self.road, (x - WIDTH, 428))
        s.blit(self.road, (x, 428))
        off = elapsed * 900
        for k in range(-1, WIDTH // 130 + 2):
            dx = k * 130 - off % 130
            pygame.draw.rect(s, (240, 214, 120), (dx, 484, 70, 5))
        x = -(elapsed * 1150) % WIDTH
        s.blit(ground, (x - WIDTH, 544))
        s.blit(ground, (x, 544))
        self.draw_side_car(V(430, 516), elapsed)
        img = _text(caption, T_TITLE - 6, WHITE)
        panel(s, (WIDTH / 2 - img.get_width() / 2 - 30, 150, img.get_width() + 60, 74), 140, 14)
        draw_text(s, caption, T_TITLE - 6, WHITE, (WIDTH / 2, 187), "center")

    def draw_airport(self, x):
        """Control tower, terminal and a parked airliner beside the road."""
        s = self.screen
        term = pygame.Rect(x + 30, 388, 250, 42)
        pygame.draw.rect(s, (150, 150, 158), term.move(4, 3))
        pygame.draw.rect(s, (214, 214, 220), term)
        pygame.draw.rect(s, (70, 110, 150), (term.left + 10, term.top + 10, term.w - 20, 12))
        for wx in range(term.left + 22, term.right - 10, 24):
            pygame.draw.line(s, (200, 214, 226), (wx, term.top + 10), (wx, term.top + 21))
        capsule(s, (120, 120, 128), (x + 2, 430), (x + 2, 330), 16)
        capsule(s, (176, 176, 184), (x, 430), (x, 330), 12)
        aa_poly(s, (54, 84, 116), [(x - 24, 330), (x + 24, 330), (x + 18, 310), (x - 18, 310)])
        pygame.draw.aaline(s, (180, 210, 230), (x - 16, 314), (x - 8, 326))
        pygame.draw.rect(s, (90, 90, 98), (x - 22, 303, 44, 8), border_radius=2)
        pygame.draw.line(s, (60, 60, 66), (x, 303), (x, 286), 2)
        aa_circle(s, (240, 60, 50) if (self.time * 2) % 1 < 0.5 else (90, 30, 30), (x, 285), 3)
        blit_center(s, soft_blob(150, 10, 120), (x + 150, 426))
        draw_airliner(s, V(x + 150, 400), 0.5, gear=True)
        bridge = [(term.right - 40, term.top + 6), (x + 190, 392), (x + 190, 404), (term.right - 40, term.top + 22)]
        aa_poly(s, (176, 178, 186), bridge)
        pygame.draw.line(s, (120, 122, 132), (x + 192, 404), (x + 192, 428), 3)
        for k in range(4):
            q = V(bridge[0]).lerp(V(bridge[1]), 0.15 + k * 0.22)
            pygame.draw.rect(s, (80, 110, 140), (q.x - 3, q.y + 3, 6, 4))
        # another jet climbing out in the distance
        t = (self.time * 0.15) % 1
        draw_airliner(s, V(x - 300 + t * 900, 300 - t * 200), 0.18, angle=14)

    def draw_flight(self, start, end, k, caption, dest_name):
        """World map with the route; a small airliner window shows the plane above the clouds."""
        s = self.screen
        s.blit(self.world_map, (0, 0))
        k = smoothstep(0, 1, clamp(k, 0, 1))
        ctrl = start.lerp(end, 0.5) - V(0, start.distance_to(end) * 0.32)

        def bez(t):
            return start * (1 - t) ** 2 + ctrl * (2 * (1 - t) * t) + end * t * t

        pts = [bez(i / 60) for i in range(61)]
        for i in range(0, 60, 2):                  # dashed route, solid where we've already flown
            col = (255, 236, 160) if i / 60 <= k else (255, 255, 255)
            pygame.draw.aaline(s, col, pts[i], pts[i + 1])
        for pos, label, col in ((start, None, (255, 255, 255)), (end, dest_name, GOLD)):
            pulse = 6 + 3 * math.sin(self.time * 5)
            gfx.aacircle(s, int(pos.x), int(pos.y), int(pulse + 4), (*col, 160))
            aa_circle(s, col, pos, 5)
            if label:
                tag(s, label, T_LABEL, col, pos + V(0, 30), 160)
        here = bez(k)
        tangent = bez(min(1, k + 0.01)) - bez(max(0, k - 0.01))
        draw_plane_icon(s, here, tangent if tangent.length_squared() > 1e-6 else end - start)
        for i in range(6):                         # clouds drifting over the map
            cx = (i * 233 + self.time * 22) % (WIDTH + 300) - 150
            blit_center(s, soft_blob(160, 60, 70, (255, 255, 255)), (cx, 120 + (i * 97) % 420))
        inset = pygame.Rect(30, HEIGHT - 230, 380, 190)
        win = self.inset_sky.copy()
        blit_center(win, radial_gradient(120, (255, 240, 200), 150, 0), (60, 30))      # sun
        aa_circle(win, (255, 250, 230), (60, 30), 12)
        for i in range(4):                         # high, slow cirrus
            cx = (i * 120 - self.time * 30) % 520 - 70
            blit_center(win, soft_blob(120, 14, 90, (255, 255, 255)), (cx, 40 + i * 9))
        for i in range(7):                         # cloud deck rushing past below the plane
            cx = (i * 140 - self.time * 260) % 680 - 150
            blit_center(win, soft_blob(150, 50, 235, (255, 255, 255)), (cx, 156 + (i % 3) * 10))
            blit_center(win, soft_blob(110, 30, 120, (200, 214, 230)), (cx + 10, 172 + (i % 3) * 10))
        pc = V(200, 86 + math.sin(self.time * 1.6) * 4)
        bank = math.sin(self.time * 0.9) * 2.5
        for j in range(26):                        # contrail from the engine
            q = pc + V(-12 - j * 7, 12 + j * 0.25 + math.sin(j * 0.7 + self.time * 3) * 0.6)
            gfx.filled_circle(win, int(q.x), int(q.y), 2 + j // 6, (255, 255, 255, max(0, 150 - j * 6)))
        draw_airliner(win, pc, 0.7, angle=bank)
        for i in range(3):
            cx = (i * 260 - self.time * 420) % 760 - 190
            blit_center(win, soft_blob(190, 54, 160, (255, 255, 255)), (cx, 184))
        s.blit(win, inset)
        pygame.draw.rect(s, (20, 18, 24), inset.inflate(8, 8), 4, border_radius=12)
        img = _text(caption, T_TITLE - 6, WHITE)
        panel(s, (WIDTH / 2 - img.get_width() / 2 - 30, 26, img.get_width() + 60, 70), 150, 14)
        draw_text(s, caption, T_TITLE - 6, WHITE, (WIDTH / 2, 61), "center")

    def draw_side_car(self, base, elapsed):
        s = self.screen
        bounce = math.sin(elapsed * 23) * 1.2
        for i in range(16):                          # dust kicked up behind the car
            age = (elapsed * 1.6 + i / 16) % 1
            p = base + V(30 - age * 220, -14 - age * 34 + math.sin(i * 7) * 6)
            aa_circle(s, (214, 182, 132, int(110 * (1 - age))), p, 6 + age * 26)
        blit_center(s, soft_blob(250, 22, 150), base + V(120, 2))
        o = base + V(0, bounce)
        body = [(0, -20), (2, -52), (14, -60), (44, -63), (58, -100), (156, -102), (182, -66),
                (232, -60), (244, -48), (244, -20)]
        pts = [o + V(x, y) for x, y in body]
        red = (178, 44, 36)
        aa_poly(s, shade(red, 0.55), pts)
        aa_poly(s, red, [o + V(x * 0.98 + 2, y * 0.96) for x, y in body])
        aa_poly(s, shade(red, 0.7), [o + V(2, -20), o + V(242, -20), o + V(242, -34), o + V(2, -34)])
        pygame.draw.aaline(s, shade(red, 1.35), o + V(14, -57), o + V(230, -56))
        glass = (58, 76, 98)
        aa_poly(s, glass, [o + V(62, -95), o + V(104, -96), o + V(104, -66), o + V(52, -66)])
        aa_poly(s, glass, [o + V(110, -96), o + V(152, -97), o + V(174, -67), o + V(110, -66)])
        aa_poly(s, (150, 176, 196), [o + V(118, -94), o + V(126, -94), o + V(116, -68), o + V(110, -68)])
        pygame.draw.aaline(s, shade(red, 0.5), o + V(107, -96), o + V(107, -22))
        pygame.draw.rect(s, (40, 40, 44), (o.x + 80, o.y - 60, 12, 3))
        pygame.draw.rect(s, (40, 40, 44), (o.x + 128, o.y - 60, 12, 3))
        pygame.draw.rect(s, (40, 40, 44), (o.x + 54, o.y - 108, 106, 6), border_radius=2)    # roof rack
        pygame.draw.rect(s, (248, 238, 196), (o.x + 236, o.y - 54, 8, 10), border_radius=2)
        pygame.draw.rect(s, (150, 16, 16), (o.x, o.y - 56, 5, 12))
        pygame.draw.rect(s, (36, 36, 40), (o.x - 4, o.y - 24, 252, 7), border_radius=3)   # bumpers/sills
        ang = elapsed * 900 / 22
        for wx in (52, 192):
            w = base + V(wx, -22)
            aa_circle(s, (40, 26, 22), w + V(0, -2), 27)                  # wheel arch
            aa_circle(s, (24, 24, 26), w, 22)
            aa_circle(s, (60, 60, 64), w, 15)
            aa_circle(s, (176, 178, 184), w, 12)
            for k in range(5):
                d = V(math.cos(ang + k * math.tau / 5), math.sin(ang + k * math.tau / 5))
                capsule(s, (110, 112, 118), w + d * 3, w + d * 10, 3)
            aa_circle(s, (90, 90, 96), w, 4)

    def draw_field(self, show_player=True):
        s, p, cam = self.screen, self.player, self.cam
        desert = self.stage["biome"] == "desert"
        s.blit(self.bg, -cam)
        n = len(self.prints)
        pc = (110, 84, 52) if desert else (46, 34, 24)
        for i, (pos, d) in enumerate(self.prints):
            q = pos - cam
            if -10 < q.x < WIDTH + 10 and -10 < q.y < HEIGHT + 10:
                aa_poly(s, (*pc, int(20 + 70 * (i + 1) / n)), oriented_ellipse(q, d, 5.5, 3, 10), aa=False)
        view = pygame.Rect(-150, -150, WIDTH + 300, HEIGHT + 300)
        for t in self.traps:
            q = t.pos - cam
            if view.collidepoint(q):
                draw_trap(s, q, t.closed)
                if t.animal:
                    draw_trapped_animal(s, q, t.animal, self.time + t.t)
        for kind, pos, d, age in self.runners:
            a = TRAP_ANIMALS[kind]
            q = pos - cam
            aa_poly(s, a["color"], oriented_ellipse(q, d, a["size"][0], a["size"][1]))
        if self.campfire:
            draw_campfire(s, self.campfire - cam, self.time)

        poses = [(sn, sn.pose(cam)) for sn in self.snakes
                 if sn is not p.held and view.collidepoint(sn.pos - cam)]
        partners = [sn.partner_pose(cam) for sn, _ in poses if sn.bonus == "mating"]
        self.shadow_layer.fill((0, 0, 0, 0))
        for pose in [pz for _, pz in poses] + partners:
            pose.shadow(self.shadow_layer)
        s.blit(self.shadow_layer, (0, 0))
        for sn, pose in poses:
            if sn.bonus == "eggs":
                draw_eggs(s, sn.pos - cam, sn.seed)
            if sn.bonus == "mating":
                sn.partner_pose(cam).draw(s, sn.sp, sn.t + 1.3)
            pose.draw(s, sn.sp, sn.t, tongue=sn.tongue_out())
            if sn.bonus == "eating":       # prey half-swallowed, rear end sticking out of the mouth
                draw_critter(s, pose.head + pose.f * (sn.sp["width"] * 0.55 + 6), -pose.f,
                             CRITTERS[sn.prey], 0, 0)
        for c in self.critters:
            if c is not p.held and view.collidepoint(c.pos - cam):
                c.draw(s, cam)
        psp = p.pos - cam
        people = []                                # y-sorted, so whoever is lower on screen is in front
        if self.friend:
            people.append((self.friend.pos.y, lambda: self.friend.draw(s, self.friend.pos - cam, self.night)))
        for hp in self.hunters():
            people.append((hp.y, lambda hp=hp: draw_person(s, hp - cam, p.pos - hp, self.time * 9, 1,
                                                           shirt=(222, 112, 32), hat=(70, 76, 44), pack=(60, 50, 40),
                                                           light=True, cap=True)))
        if show_player:
            people.append((p.pos.y, lambda: p.draw(s, psp, light=self.night)))
        for _, draw_fn in sorted(people, key=lambda e: e[0]):
            draw_fn()
        if p.held:
            h = p.held
            if isinstance(h, Snake):
                pose = h.pose(cam)
                self.shadow_layer.fill((0, 0, 0, 0))
                pose.shadow(self.shadow_layer, lift=2.2)
                s.blit(self.shadow_layer, (0, 0))
                pose.draw(s, h.sp, h.t, tongue=h.tongue_out(), hood=h.state == "striking")
            else:
                h.draw(s, cam)
        self.draw_canopies()

        if not self.night:
            t = 1 - self.day_left / NIGHT_WAIT_SECONDS          # golden hour -> dusk -> blue hour
            col = mix((255, 255, 255), (255, 196, 150), t * 2) if t < 0.5 \
                else mix((255, 196, 150), (70, 74, 128), (t - 0.5) * 2)
            self.tint.fill(col)
            s.blit(self.tint, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        else:
            extra = []
            if self.friend and self.friend.joined:
                f = self.friend.facing
                beam = pygame.transform.rotate(self.small_beam, -math.degrees(math.atan2(f.y, f.x)))
                extra.append((beam, self.friend.pos - cam - V(0, PERSON_HAND_Y) + f * 12))
            if self.campfire:
                flick = 1 + 0.05 * math.sin(self.time * 11)
                extra.append((self.fire_light, self.campfire - cam + (flick, 0)))
            for hp in self.hunters():
                extra.append((self.lantern, hp - cam))
            self.draw_lighting(psp - V(0, PERSON_HAND_Y) + p.facing * 14, p.facing, NIGHT_COLOR, 228, extra)
            # Eye shine hints at animals outside the beam - keeps the surprise without being unfair.
            for a in self.snakes + self.critters:
                e = a.pos - cam
                if a is not p.held and 0 < e.x < WIDTH and 0 < e.y < HEIGHT and a.pos.distance_to(p.pos) < 450:
                    self.eye_glint(e)
        if p.poison > 0 and p.poison_kind == "neuro":     # neurotoxin: vision blurs and darkens in waves
            wave = 0.5 + 0.5 * math.sin(self.time * 2.2)
            self.dizzy_vignette.set_alpha(int(120 + 135 * wave))     # a copy: never touch the shared vignette
            s.blit(self.dizzy_vignette, (0, 0))
            s.blit(self.dizzy_vignette, (0, 0))
            gfx.box(s, s.get_rect(), (60, 20, 90, int(30 + 30 * wave)))
        if show_player:
            self.draw_field_labels(psp)

    def draw_canopies(self):
        """Tree tops are drawn above everything; the one you stand under turns see-through."""
        p, cam = self.player, self.cam
        for t in self.trees:
            q = t["pos"] - cam
            r = t["canopy"]
            if -r * 1.3 < q.x < WIDTH + r * 1.3 and -r * 1.3 < q.y < HEIGHT + r * 1.3:
                spr = t["sprite"]
                spr.set_alpha(110 if p.pos.distance_to(t["pos"]) < r * 1.05 else 255)
                sway = V(math.sin(self.time * 0.8 + t["sway"]), math.cos(self.time * 0.6 + t["sway"])) * 1.5
                blit_center(self.screen, spr, q + sway)
                if t["hidden"]:            # a tail hangs out of the leaves - sharp eyes can spot it
                    sp = t["hidden"]
                    base = q + V(r * 0.45, r * 0.25)
                    pts = [base + V(math.sin(self.time * 2 + k * 0.6) * k * 0.8, k * 4) for k in range(7)]
                    for a, b in zip(pts, pts[1:]):
                        capsule(self.screen, sp["color"], a, b, max(2, 5 - (b - base).length() / 8))

    def draw_field_labels(self, psp):
        s, p, cam = self.screen, self.player, self.cam
        target = None if p.held else self.nearest_pickable(140)
        if target:
            if isinstance(target, Critter):
                label = target.look["name"]
            else:
                if "book" in p.inventory:          # the book tells you how dangerous it is
                    label = f"{target.sp['name']} · {BITES[target.sp['bite']]['label']}"
                else:
                    label = "?"
                if target.bonus:
                    label = tr(label) + tr(" - נדיר!")
            in_reach = target.pos.distance_to(p.pos) < PICKUP_RANGE
            tag(s, label, T_LABEL, GOLD if in_reach else WHITE, target.pos - cam - (0, 40), 150)
        f = self.friend
        if f:
            fq = f.pos - cam
            if not f.joined and f.pos.distance_to(p.pos) < 260:
                tag(s, "חבר", T_LABEL, GOLD, fq - (0, 72), 150)
            elif f.joined and f.target and (self.time % 4) < 1.6:
                tag(s, "שם! נחש!", T_LABEL, (150, 210, 255), fq - (0, 72), 150)
        if self.alert:
            secs = max(0, math.ceil(self.alert["t"]))
            tag(s, f"ציידים מתקרבים! נשארו {secs} שניות לשחרר את החיה", T_MSG, (255, 120, 100), (WIDTH / 2, 170), 200)
        if p.stuck > 0:
            tag(s, "תקועים במלכודת!", T_LABEL, (255, 120, 100), psp - (0, 76), 190)
        if p.shout_t > 0:                         # the character's reaction to a bite
            tag(s, p.shout, T_LABEL, (255, 240, 220), psp - (0, 122 if p.constrict > 0 else 100), 200)
        if p.constrict > 0:
            left = CONSTRICT_TAPS - p.constrict_taps
            tag(s, f"רווח! עוד {left}", T_MSG, (255, 200, 120), psp - (0, 84), 200)
        if p.held and p.held.state == "striking":
            frac = p.held.strike_timer / STRIKE_WINDOW
            rect = pygame.Rect(0, 0, 70, 70)
            rect.center = psp - V(0, 24)
            pygame.draw.arc(s, (60, 0, 0), rect, 0, math.tau, 6)
            pygame.draw.arc(s, RED, rect, math.pi / 2, math.pi / 2 + math.tau * min(1, frac), 6)
            tag(s, "רווח!", T_MSG, (255, 110, 96), psp - (0, 84), 190)
        if self.cave:
            self.draw_cave_arrow(psp)

    def eye_glint(self, e):
        gfx.filled_circle(self.screen, int(e.x), int(e.y), 5, (255, 220, 120, 45))
        aa_circle(self.screen, (255, 232, 140), e, 1.6)

    def draw_cave_arrow(self, psp):
        v = self.cave - self.player.pos
        if v.length() < 250:
            word = "מערה" if self.stage["boss"] == "mother" else "קניון"
            tag(self.screen, word, T_LABEL, GOLD, self.cave - self.cam - (0, 130))
            return
        v = v.normalize()
        bob = math.sin(self.time * 5) * 4
        tip = psp + v * (86 + bob)
        pts = [tip, tip - v * 26 + v.rotate(90) * 13, tip - v * 18, tip - v * 26 - v.rotate(90) * 13]
        blit_center(self.screen, soft_blob(50, 50, 70, (255, 200, 80)), tip - v * 12)
        aa_poly(self.screen, (60, 40, 10), [q + V(2, 2) for q in pts])
        aa_poly(self.screen, GOLD, pts)

    def draw_cage(self):
        s = self.screen
        self.draw_field(show_player=False)
        gfx.box(s, s.get_rect(), (0, 0, 0, 150))
        cage = pygame.Rect(0, 0, 220, 200)
        cage.center = (WIDTH / 2, HEIGHT / 2 + 20)
        draw_person(s, V(cage.center) + (0, 40), V(0, 1), 0, 0, hook=False)
        for x in range(cage.left, cage.right + 1, 22):
            capsule(s, (40, 40, 44), (x + 2, cage.top), (x + 2, cage.bottom), 6)
            capsule(s, (130, 130, 138), (x, cage.top), (x, cage.bottom), 4)
        for y in (cage.top, cage.bottom):
            capsule(s, (110, 110, 118), (cage.left, y), (cage.right, y), 8)
        tag(s, "נתפסתם! הציידים הכניסו אתכם לכלוב", T_MSG, (255, 130, 110), (WIDTH / 2, 150), 200)
        tag(s, f"-{CAGE_PENALTY} נקודות · משתחררים בעוד {max(0, math.ceil(self.timer))}", T_LABEL, WHITE,
            (WIDTH / 2, 195), 180)

    def draw_boss(self):
        s, m, p = self.screen, self.boss, self.player
        s.blit(self.arena_bg, (0, 0))
        poses = [(b, b.pose()) for b in self.babies]
        self.shadow_layer.fill((0, 0, 0, 0))
        for _, pose in poses:
            pose.shadow(self.shadow_layer)
        if isinstance(m, Bull):
            m.shadow(self.shadow_layer)
            s.blit(self.shadow_layer, (0, 0))
            m.draw(s)
            name, max_hp = "השור הגדול", BULL_HP
        else:
            mpose = m.pose()
            mpose.shadow(self.shadow_layer)
            s.blit(self.shadow_layer, (0, 0))
            if m.state == "windup":     # telegraph: angry red glow under her head
                blit_center(s, soft_blob(120, 120, 120, (255, 40, 20)), mpose.head)
            for b, pose in poses:
                pose.draw(s, BABY_LOOK, b.t, tongue=(b.t % 1.8) < 0.3)
            mpose.draw(s, BOSS_LOOK, m.t, flash=min(1, m.flash / 0.12), tongue=m.state in ("windup", "approach"))
            name, max_hp = "אמא הנחשה הגדולה", BOSS_HP
        p.draw(s, p.pos, light=True)
        shaft_pos = V(WIDTH / 2, HEIGHT / 2 - 10)
        if isinstance(m, Bull):        # open canyon at dusk: dim but not pitch dark
            self.draw_lighting(p.pos - V(0, PERSON_HAND_Y) + p.facing * 14, p.facing, (30, 16, 40), 120,
                               [(self.shaft, shaft_pos)])
        else:
            self.draw_lighting(p.pos - V(0, PERSON_HAND_Y) + p.facing * 14, p.facing, (6, 4, 3), 178,
                               [(self.shaft, shaft_pos)])
            for b, pose in poses:       # babies' eyes catch the light so they're never invisible
                self.eye_glint(pose.head + pose.f * 3)
        for i in range(36):         # dust drifting in the light
            q = shaft_pos + V(math.sin(self.time * 0.21 + i * 1.7) * 300 * ((i * 37) % 10 / 10),
                              math.cos(self.time * 0.17 + i * 2.3) * 200 * ((i * 53) % 10 / 10))
            gfx.filled_circle(s, int(q.x), int(q.y), 1 + i % 2, (255, 236, 200, 50))
        w = 420
        panel(s, (WIDTH / 2 - w / 2 - 16, 10, w + 32, 54), 160, 12)
        draw_text(s, name, T_LABEL, WHITE, (WIDTH / 2, 15), "midtop")
        bar(s, (WIDTH / 2 - w / 2, 40, w, 14), max(0, m.hp) / max_hp, (200, 40, 34), rtl=True)

    def draw_hud(self):
        """Health top-right (Hebrew readers start there), stage + points top-left, key hints under health."""
        s, p = self.screen, self.player
        hp = max(0, math.ceil(p.hp))
        hpr = pygame.Rect(WIDTH - 314, 12, 300, 80)
        panel(s, hpr)
        beat = max(0.0, math.sin(self.time * 9)) if hp <= 30 else 0.0   # low health: heart pounds, bar flashes
        k = 1 + 0.25 * beat
        heart = V(hpr.right - 24, hpr.top + 26)
        aa_circle(s, RED, heart + V(-4.5, -3) * k, 5.5 * k)
        aa_circle(s, RED, heart + V(4.5, -3) * k, 5.5 * k)
        aa_poly(s, RED, [heart + V(-10, -1) * k, heart + V(10, -1) * k, heart + V(0, 10) * k])
        aa_circle(s, (255, 160, 150), heart + V(-5, -5) * k, 1.6)
        col = mix(mix(RED, GREEN, smoothstep(25, 70, hp)), (255, 236, 228), 0.55 * beat)
        if p.poison > 0:                           # poisoned: sickly green-purple bar
            col = mix((120, 70, 150), (110, 200, 70), 0.5 + 0.5 * math.sin(self.time * 6))
        bar(s, (hpr.left + 52, hpr.top + 18, 200, 16), min(hp, PLAYER_START_HP) / PLAYER_START_HP, col, rtl=True)
        if hp > PLAYER_START_HP:
            bar(s, (hpr.left + 52, hpr.top + 38, 200, 6),
                (hp - PLAYER_START_HP) / (PLAYER_MAX_HP - PLAYER_START_HP), GOLD, (30, 26, 12), rtl=True)
        draw_text(s, str(hp), T_LABEL, WHITE, (hpr.left + 14, hpr.top + 16))
        y = hpr.top + 62                            # healing supplies row
        x = hpr.right - 24
        if "medkit" in p.inventory:
            draw_medkit_icon(s, V(x, y), 0.45)
            draw_text(s, f"×{p.medkit_uses}", T_HINT, WHITE, (x - 14, y - 9), "topright")
            x -= 62
        if "antivenom" in p.inventory:
            draw_vial_icon(s, V(x, y - 10), 0.85)
            draw_text(s, f"×{p.antivenom}", T_HINT, WHITE, (x - 10, y - 9), "topright")
            x -= 56
        if p.poison > 0:
            kind_txt = {"hemo": "ארס דם", "neuro": "ארס עצבי", "mild": "נפיחות"}.get(p.poison_kind, "מורעלים")
            kind_col = {"hemo": (255, 130, 110), "neuro": (200, 160, 255), "mild": (240, 214, 120)}.get(
                p.poison_kind, (170, 230, 110))
            draw_text(s, f"{kind_txt}! {math.ceil(p.poison)}", T_HINT, kind_col, (hpr.left + 14, y - 9))

        field = self.state == "field"
        rp = pygame.Rect(14, 12, 300, 76 + (32 if field else 0))
        panel(s, rp)
        draw_text(s, f"שלב {self.stage_i + 1} · {self.stage['title']}", T_LABEL, WHITE, (rp.right - 14, rp.top + 10),
                  "topright")
        draw_text(s, f"{p.points} נק'", T_LABEL, GOLD, (rp.left + 14, rp.top + 10))
        y = rp.top + 42
        r = draw_text(s, f"התקדמות: {min(self.stage_earned, TARGET_POINTS)} / {TARGET_POINTS}", T_HINT, GOLD,
                      (rp.right - 14, y), "topright")
        bar(s, (rp.left + 14, y + 3, r.left - rp.left - 28, 10), self.stage_earned / TARGET_POINTS, GOLD,
            (36, 30, 14), rtl=True)
        if field:
            y = rp.top + 72
            status = "לילה" if self.night else f"ללילה: {max(0, int(self.day_left))} שניות"
            r = draw_text(s, status, T_LABEL, WHITE, (rp.right - 14, y), "topright")
            icon = V(r.left - 14, r.centery)
            if self.night:
                aa_circle(s, (230, 230, 210), icon, 7)
                aa_circle(s, (40, 38, 46), icon + (3, -2), 6)
            else:
                aa_circle(s, (255, 196, 90), icon, 6)
                for a in range(0, 360, 45):
                    d = V(1, 0).rotate(a)
                    pygame.draw.aaline(s, (255, 196, 90), icon + d * 8, icon + d * 11)
            draw_text(s, f"נחשים: {len(p.caught)} · חיות: {len(p.animals)}", T_HINT, WHITE, (rp.left + 14, y + 2))
        if self.story and self.state in ("house", "field"):
            self.draw_quests(rp.bottom + 8)
        self.draw_hints()

    def hints(self):
        """Only the keys that matter right now."""
        p = self.player
        out = []
        if self.state == "house":
            if any(p.pos.distance_to(HOUSE_ITEMS[k]["pos"]) < 60 for k in self.items_left):
                out.append(("Enter", "לקחת"))
            elif p.pos.distance_to(TERRARIUM) < 100:
                out.append(("Enter", "להאכיל" if self.pet else "לשים נחש בטרריום"))
            elif p.pos.distance_to(HOUSE_DOOR) < 70:
                out.append(("Enter", "לצאת לאוטו"))
            else:
                out += [("WASD", "תזוזה"), ("עכבר", "מבט")]
                if "book" in p.inventory:
                    out.append(("B", "ספר"))
        elif self.state == "field":
            f = self.friend
            if p.constrict > 0:
                out.append(("רווח", "להשתחרר"))
            elif p.held and p.held.state == "striking":
                out.append(("רווח", "להצמיד"))
            elif p.held:
                out += [("E", "לשק"), ("Enter", "לשחרר")]
            elif self.cave and p.pos.distance_to(self.cave) < 80:
                out.append(("Enter", "להיכנס"))
            elif any(t.animal and t.pos.distance_to(p.pos) < 60 for t in self.traps):
                out.append(("T", "לשחרר מהמלכודת"))
            elif f and not f.joined and p.pos.distance_to(f.pos) < 80:
                out.append(("Enter", "לדבר עם החבר"))
            elif self.nearest_pickable():
                out.append(("Enter", "להרים"))
            else:
                out += [("WASD", "תזוזה"), ("עכבר", "פנס" if self.night else "מבט")]
                if "book" in p.inventory:
                    out.append(("B", "ספר"))
        elif self.state == "boss":
            out += [("רווח", "מכה"), ("עכבר", "כיוון")]
        if self.state in ("field", "boss"):
            if p.poison > 0 and p.poison_kind in ("hemo", "neuro") and p.antivenom > 0:
                out.insert(0, ("V", "נסיוב"))
            if p.hp < PLAYER_START_HP * 0.6 and p.medkit_uses > 0:
                out.append(("F", "עזרה ראשונה"))
        if self.state != "house" and p.points >= HEAL_COST and p.hp < PLAYER_MAX_HP:
            out.append(("H", "לקנות חיים"))
        if self.story and self.state in ("house", "field"):
            out.append(("Tab", "סגירת משימות" if self.quests_open else "משימות"))
        return out

    def draw_hints(self):
        s = self.screen
        x = WIDTH - 14
        for key, label in self.hints():      # laid out right-to-left: key badge, then what it does
            kimg = _text(key, T_HINT, (24, 22, 26))
            limg = _text(label, T_HINT, (232, 232, 232))
            kw = kimg.get_width() + 14
            r = pygame.Rect(0, 100, kw + limg.get_width() + 22, 28)
            r.right = x
            panel(s, r, 160, 8)
            key_r = pygame.Rect(0, r.top + 4, kw, 20)
            key_r.right = r.right - 5
            pygame.draw.rect(s, (150, 146, 136), key_r.move(0, 2), border_radius=5)
            pygame.draw.rect(s, (236, 232, 222), key_r, border_radius=5)
            s.blit(kimg, kimg.get_rect(center=key_r.center))
            s.blit(limg, limg.get_rect(midright=(key_r.left - 7, r.centery)))
            x = r.left - 6

    def draw_toast(self):
        a = clamp(min(self.msg_timer * 3, (self.msg_total - self.msg_timer) * 6), 0, 1)
        img = text_outlined(self.msg, T_MSG, GOLD)
        w, h = img.get_width() + 40, img.get_height() + 14
        toast = pygame.Surface((w, h), pygame.SRCALPHA)
        toast.blit(_panel_surf(w, h, 225, 14), (0, 0))
        toast.blit(img, (20, 7))
        toast.set_alpha(int(255 * a))
        y = 470 if self.state == "house" else HEIGHT - 46     # in the house: open floor, clear of door + terrarium
        self.screen.blit(toast, toast.get_rect(center=(WIDTH / 2, y + (1 - a) * 12)))

    def end_snake(self, look, width=30):
        x = (self.time * 90) % (WIDTH + 500) - 250
        pose = SnakePose(wave_spine(V(x, 580), 0.0, 260, 40, self.time, 22, freq=3, k=0.35), width)
        self.shadow_layer.fill((0, 0, 0, 0))
        pose.shadow(self.shadow_layer)
        self.screen.blit(self.shadow_layer, (0, 0))
        pose.draw(self.screen, look, self.time, tongue=(self.time % 2.2) < 0.3)
        return pose

    def draw_clear(self):
        s, p = self.screen, self.player
        s.blit(self.end_bg, (0, 0))
        caught_here = [sp for sp in self.stage["species"] if sp["name"] in p.caught]
        self.end_snake(max(caught_here, key=lambda sp: sp["points"]) if caught_here else self.stage["species"][0])
        panel(s, (WIDTH / 2 - 330, 140, 660, 340), 150, 18)
        blit_center(s, radial_gradient(260, (255, 200, 90), 60, 0), (WIDTH / 2, 205))
        title = "ניצחתם את אמא הנחשה הגדולה!" if self.stage["boss"] == "mother" else f"שלב {self.stage_i + 1} הושלם!"
        if self.story:
            title = f"פרק {self.stage_i + 1} הושלם!"
        draw_text(s, title, T_TITLE, GOLD, (WIDTH / 2, 205), "center")
        nxt = STAGES[self.stage_i + 1]
        draw_text(s, f"הבא בתור: שלב {self.stage_i + 2} - {nxt['title']}", T_MSG, WHITE, (WIDTH / 2, 268), "center")
        draw_text(s, f"נקודות בשלב: {self.stage_earned} · סה\"כ נחשים: {len(p.caught)}", T_LABEL, (220, 220, 220),
                  (WIDTH / 2, 330), "center")
        draw_text(s, "Enter - חוזרים הביתה ויוצאים לשלב הבא", T_LABEL, GOLD, (WIDTH / 2, 420), "center")
        if self.story:
            blit_center(s, text_outlined(f"דרגה חדשה: {RANKS[self.stage_i + 1]}", T_MSG, GOLD), (WIDTH / 2, 376))

    def draw_end(self):
        s, p = self.screen, self.player
        s.blit(self.end_bg, (0, 0))
        won = self.state == "won"
        if won:
            pose = self.end_snake(NEW_SPECIES_LOOK, 34)
            tag(s, "זן חדש!", T_LABEL, GOLD, pose.head - (0, 40), 160)
        else:
            self.end_snake(SPECIES[2])
        panel(s, (WIDTH / 2 - 380, 120, 760, 370), 150, 18)
        if won:
            blit_center(s, radial_gradient(280, (255, 200, 90), 60, 0), (WIDTH / 2, 190))
            draw_text(s, "תעודת זואולוג" if self.story else "ניצחתם את השור הגדול!", T_TITLE, GOLD,
                      (WIDTH / 2, 180), "center")
            draw_text(s, "ומצאתם זן חדש של נחשים - שעוד אף אחד לא ראה", T_MSG, WHITE, (WIDTH / 2, 240), "center")
            draw_text(s, "אתם והחבר שלכם - הזואולוגים המצליחים בעולם!", T_MSG, GOLD, (WIDTH / 2, 285), "center")
            rarest = max((sp for st in STAGES for sp in st["species"] if sp["name"] in p.caught),
                         key=lambda sp: sp["points"], default=None)
            if rarest:
                draw_text(s, f"הנחש הכי נדיר שתפסתם: {rarest['name']}", T_LABEL, (220, 220, 220),
                          (WIDTH / 2, 335), "center")
            if self.story:
                stars = [q for ch in STORY for q in ch["home"] + ch["field"] if q["optional"]]
                got = sum(1 for q in stars if q["id"] in self.story.done)
                draw_text(s, f"דרגה: {RANKS[-1]} · משימות בונוס: {got} / {len(stars)}", T_LABEL, GOLD,
                          (WIDTH / 2, 358), "center")
        else:
            draw_text(s, "החיים נגמרו...", T_TITLE, RED, (WIDTH / 2, 220), "center")
        draw_text(s, f"נחשים שנתפסו: {len(p.caught)} · חיות: {len(p.animals)}", T_MSG, WHITE,
                  (WIDTH / 2, 385), "center")
        draw_text(s, "R - לשחק שוב | Esc - הגדרות ויציאה", T_LABEL, (210, 210, 210), (WIDTH / 2, 445), "center")

    # ----------------------------------------------------------------- loop
    def run(self):
        while True:
            dt = min(self.clock.tick(FPS) / 1000, 0.05)
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    self.audio.save()
                    return
                if ev.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
                    self.mouse_t = self.time
                if ev.type == pygame.KEYDOWN:
                    self.handle_key(layout_free_key(ev))
                if ev.type == pygame.TEXTINPUT:
                    self.handle_text(ev.text)
            self.update(dt)
            self.draw()


def main():
    pygame.mixer.pre_init(22050, -16, 2, 512)    # the synthesized sounds are made at this rate
    pygame.init()
    pygame.display.set_icon(pygame.image.load(ICON_PATH))    # must come before the window opens
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Snakes - נחשים")
    screen.fill((0, 0, 0))
    draw_text(screen, "Loading...", 28, WHITE, (WIDTH / 2, HEIGHT / 2), "center")
    pygame.display.flip()
    Game(screen).run()
    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
