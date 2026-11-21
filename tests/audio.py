import os, sys, wave
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")      # a real mixer, but nothing comes out of the speakers
sys.path.insert(0, "/Users/ASUS/PycharmProjects/snakes_game")
import pygame
pygame.mixer.pre_init(22050, -16, 2, 512)
import main as M
import sound
OUT = sys.argv[1]
pygame.init(); screen = pygame.display.set_mode((M.WIDTH, M.HEIGHT))
g = M.Game(screen)
SETTINGS = os.path.join(OUT, "settings.json")
os.makedirs(OUT, exist_ok=True)
if os.path.exists(SETTINGS):
    os.remove(SETTINGS)
g.audio = sound.Audio(settings_path=SETTINGS)            # the game mutes itself under the dummy video driver
assert g.audio.ok, "mixer did not start"
played, tracks = [], []
real_play, real_jingle = g.audio.play, g.audio.jingle
g.audio.play = lambda name, volume=1.0: (played.append(name), real_play(name, volume))
g.audio.jingle = lambda name: (played.append("jingle:" + name), real_jingle(name))
K = pygame; p = g.player


def step(n=1):
    for _ in range(n):
        g.update(1 / 60); g.draw()
        if g.audio.music_name and (not tracks or tracks[-1] != g.audio.music_name):
            tracks.append(g.audio.music_name)


def key(k): g.handle_key(k); step()


# every effect, ambience, track and jingle renders and is a real sound
for name, snd in g.audio.sfx.items():
    assert snd.get_length() > 0.01, name
while g.audio.backlog:
    g.audio.warm_up(1.0)
assert set(g.audio.jingles) == set(sound.JINGLES)
assert all(not t.todo() for t in g.audio.tracks.values())

# name screen -> title -> house -> trip -> field
g.handle_text("נוי"); key(K.K_RETURN); step(5)
key(K.K_DOWN); key(K.K_RETURN); step(40)                 # free play
for k, v in M.HOUSE_ITEMS.items():
    p.pos = M.V(v["pos"]); step(); key(K.K_RETURN)
p.pos = M.V(M.HOUSE_DOOR); key(K.K_RETURN); step(40)
assert g.state == "travel" and g.audio.scene == "drive", g.audio.scene
while g.state == "travel":
    key(K.K_RETURN); step(30)
assert g.state == "field" and g.audio.scene == "desert_day"
# desert day: no constant wind bed, only gusts now and then
assert not g.audio.bed_ch[g.audio.bed_i].get_busy() or g.audio.bed_gain == 0
class EventSpy:                                          # count gusts (the dummy driver doesn't play in real time)
    def __init__(self, ch): self.ch, self.played = ch, []
    def play(self, snd): self.played.append(snd); return self.ch.play(snd)
    def get_busy(self): return False
    def __getattr__(self, k): return getattr(self.ch, k)
spy = g.audio.event_ch = EventSpy(g.audio.event_ch)
for _ in range(60 * 40):                                  # 40 s of game time, ambience only
    g.audio.update(1 / 60, "stage0", "desert_day")
gusts = len(spy.played)
assert all(s in [g.audio.ambience[n] for n in sound.GUSTS] for s in spy.played)
assert 2 <= gusts <= 7, f"gusts in 40s: {gusts}"
g.audio.event_ch = spy.ch
print("wind gusts in 40 s of desert day:", gusts)
key(K.K_n); step(40)
assert g.audio.scene == "desert_night" and "night" in played
# animals are silent until caught; then the critter / snake is heard
n0 = len(played)
step(120)
assert not {"squeak", "croak", "snake_angry", "snake_calm"} & set(played[n0:]), played[n0:]
gerbil = M.Critter("gerbil", p.pos + (20, 0)); g.critters.append(gerbil)
key(K.K_RETURN); assert played[-1] == "squeak", played[-3:]
key(K.K_e)
# a venomous bite, then a pinned + bagged snake
p.hp = 400
viper = next(s for s in g.stage["species"] if s["bite"] == "hemo")
for pin in (False, True):
    sn = M.Snake(viper, p.pos + (20, 0), bonus_ok=False); g.snakes.append(sn)
    M.random.seed(1); key(K.K_RETURN)
    if pin:
        key(K.K_SPACE)
    else:
        step(60)
    key(K.K_e)
# M mutes / unmutes everything
key(K.K_m); assert g.audio.settings["muted"] and g.audio.gain("sfx") == 0 and g.audio.gain("music") == 0
key(K.K_m); assert not g.audio.settings["muted"] and g.audio.gain("sfx") > 0
# Esc menu: pauses the game, sliders move, settings are saved and come back on the next launch
key(K.K_ESCAPE); assert g.menu_open
pos0 = M.V(p.pos); step(30); assert p.pos == pos0, "game should be paused under the menu"
music0 = g.audio.settings["music"]
key(K.K_DOWN); key(K.K_LEFT); key(K.K_LEFT)               # row 2: music, two steps down
assert abs(g.audio.settings["music"] - (music0 - 2 * M.VOLUME_STEP)) < 1e-6
for _ in range(30):
    key(K.K_RIGHT)
assert g.audio.settings["music"] == 1.0
key(K.K_DOWN); key(K.K_DOWN); key(K.K_DOWN)               # voices row: switch the dialogue blips off
key(K.K_RETURN); assert g.audio.settings["voices"] is False
pygame.image.save(screen, f"{OUT}/sound_menu.png")
key(K.K_ESCAPE); assert not g.menu_open
again = sound.Audio(enabled=False, settings_path=SETTINGS)
assert again.settings["music"] == 1.0 and again.settings["voices"] is False, again.settings
g.audio.settings.update(sound.DEFAULT_SETTINGS)
# boss fight and the game-over / victory stingers
g.stage_earned = 100; g.check_goal(); p.pos = M.V(g.cave); key(K.K_RETURN); step(60)
assert g.state == "boss"
g.boss.pos = p.pos + p.facing * 60; key(K.K_SPACE)
assert played[-1] in ("boss_hit", "hit", "squish"), played[-3:]
p.hp = 0; step(5)
assert g.state == "dead"
step(30)
g.state = "won"; step(5)

for need in ("ui_select", "pickup", "door", "night", "snake_angry", "bite_hard", "pin", "bag", "squeak",
             "cave", "jingle:dead", "jingle:won"):
    assert need in played, f"missing sound: {need}"
for need in ("title", "house", "travel", "stage0", "boss"):
    assert need in tracks, f"track never played: {need} ({tracks})"
print("sounds played:", len(played), "distinct:", len(set(played)))
print("music tracks in order:", " -> ".join(tracks))

# WAV previews: every effect, plus the first 16 bars of each track mixed down, to listen to
def save(name, buf):
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sound.RATE)
        w.writeframes(sound.array("h", [int(32767 * max(-1, min(1, x))) for x in buf]).tobytes())


os.makedirs(OUT, exist_ok=True)
for name, (fn, target) in sound.SFX.items():
    save("sfx_" + name, sound.level(fn(), target))
for name, fn in list(sound.AMBIENT_BEDS.items()) + list(sound.AMBIENT_EVENTS.items()):
    save("amb_" + name, sound.level(fn(), sound.AMBIENT_LEVEL[name.rstrip("0123456789")]))
for name, spec in sound.TRACKS.items():
    t = sound.Track(spec)
    out = []
    for step_i in range(16 * 16):
        for inst, gn, length, by_step in t.voices:
            for tok, n in by_step.get(step_i % length, ()):
                buf = sound.DRUMS[tok]() if inst == "drums" else sound.INSTRUMENTS[inst](sound.note(tok), n * t.step_secs)
                sound.mix_at(out, buf, sound.secs(step_i * t.step_secs), gn * t.level * 0.45)
    save("music_" + name, out)
for name in sound.JINGLES:
    save("jingle_" + name, sound.render_jingle(name))
print(f"OK: audio works; WAV previews written to {OUT}")
