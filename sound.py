"""
Sound library for Snakes: every sound effect, ambient loop and music track is synthesized in code
at startup (no audio files), the same way the game's art is drawn procedurally.

Pure Python + pygame.mixer, no numpy:
  * instruments   - Karplus-Strong plucked strings (oud / guitar / harp), marimba, flute, whistle,
                    square lead, bass, pad, bell, and a drum kit with a darbuka (dum / tak)
  * SFX           - a named library (Audio.play("bite")) of short one-shots, each levelled to a loudness target
  * ambience      - per scene: a quiet looping bed (crickets, engine...) plus random one-shot events
                    (wind gusts, bird calls, leaves) at random gaps and stereo positions
  * music         - a tiny step sequencer: every scene has a looping track written as note patterns;
                    each distinct note is rendered once and triggered on reserved mixer channels
  * jingles       - stage clear / victory / game over stingers

Usage from the game:
    audio = Audio()                     # after pygame.init()
    audio.play("pickup")
    audio.update(dt, music="stage0", ambient="desert_night")   # every frame
    audio.adjust("music", -0.1); audio.save()                 # the settings menu
"""
import json
import math
import os
import random
import time
from array import array

import pygame

RATE = 22050                                     # replaced by the mixer's real rate on init
TAU = math.tau
MUSIC_CHANNELS = 16                              # reserved channels: music voices, then ambience + jingles
BED_A, BED_B, AMB_EVENT, STINGER = range(MUSIC_CHANNELS, MUSIC_CHANNELS + 4)
RESERVED = MUSIC_CHANNELS + 4

# The house mix (on top of the player's sliders): music bus vs. ambience bus. Effects are levelled one by
# one in SFX, music tracks by their 'level' in TRACKS, so these two set the balance between the buses.
MUSIC_BASE = 1.0
AMBIENT_BASE = 0.9


# ------------------------------------------------------------- primitives ---
def secs(n):
    return int(n * RATE)


def midi_hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


_NOTE = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)


def note(name):
    """'C4' -> 60, 'F#3' -> 54, 'Bb4' -> 70."""
    n = _NOTE[name[0]]
    i = 1
    while i < len(name) and name[i] in "#b":
        n += 1 if name[i] == "#" else -1
        i += 1
    return n + 12 * (int(name[i:]) + 1)


TABLE = 2048
MASK = TABLE - 1


def _table(harmonics):
    t = [0.0] * TABLE
    for k, amp in harmonics:
        for i in range(TABLE):
            t[i] += amp * math.sin(TAU * k * i / TABLE)
    peak = max(abs(v) for v in t) or 1.0
    return [v / peak for v in t]


SINE = _table([(1, 1)])
TRI = _table([(k, (-1) ** ((k - 1) // 2) / k ** 2) for k in range(1, 16, 2)])
SAW = _table([(k, 1 / k) for k in range(1, 14)])
SQUARE = _table([(k, 1 / k) for k in range(1, 14, 2)])
FLUTE = _table([(1, 1), (2, 0.12), (3, 0.22), (4, 0.04)])
PAD = _table([(1, 1), (2, 0.3), (3, 1 / 9), (5, 1 / 25), (7, 1 / 49)])
REED = _table([(1, 1), (2, 0.5), (3, 0.35), (4, 0.2), (5, 0.12)])


def osc(table, n, f0, f1=None, vib=0.0, vib_rate=5.5, phase=0.0):
    """Wavetable oscillator. f1 = exponential glide target, vib = vibrato depth (fraction)."""
    out = [0.0] * n
    k = TABLE / RATE
    ph = phase * TABLE
    if f1 is None and not vib:
        step = f0 * k
        for i in range(n):
            out[i] = table[int(ph) & MASK]
            ph += step
        return out
    f = f0
    r = (f1 / f0) ** (1 / max(1, n)) if f1 else 1.0
    vk = TAU * vib_rate / RATE
    for i in range(n):
        out[i] = table[int(ph) & MASK]
        ph += f * k * (1 + vib * math.sin(i * vk)) if vib else f * k
        f *= r
    return out


def noise(n, seed=1):
    rnd = random.Random(seed).random
    return [rnd() * 2 - 1 for _ in range(n)]


def lowpass(buf, cutoff, cutoff_end=None):
    """One-pole low-pass, optionally sweeping its cutoff (Hz)."""
    out = [0.0] * len(buf)
    y = 0.0
    n = len(buf)
    if cutoff_end is None:
        a = 1 - math.exp(-TAU * cutoff / RATE)
        for i, x in enumerate(buf):
            y += a * (x - y)
            out[i] = y
        return out
    for i, x in enumerate(buf):
        c = cutoff + (cutoff_end - cutoff) * i / n
        y += (1 - math.exp(-TAU * c / RATE)) * (x - y)
        out[i] = y
    return out


def highpass(buf, cutoff):
    lo = lowpass(buf, cutoff)
    return [x - l for x, l in zip(buf, lo)]


def bandpass(buf, lo, hi):
    return lowpass(highpass(buf, lo), hi)


def env(buf, attack=0.005, tau=None, release=0.02, power=None):
    """Shape a buffer in place: linear attack, exponential (tau secs) or power decay, short release."""
    n = len(buf)
    a = max(1, secs(attack))
    r = max(1, secs(release))
    dk = math.exp(-1 / (tau * RATE)) if tau else 1.0
    g = 1.0
    for i in range(n):
        v = g
        if i < a:
            v *= i / a
        if power:
            v *= (1 - i / n) ** power
        if i > n - r:
            v *= (n - i) / r
        buf[i] *= v
        g *= dk
    return buf


def gain(buf, g):
    return [x * g for x in buf]


def add(*bufs):
    n = max(len(b) for b in bufs)
    out = [0.0] * n
    for b in bufs:
        for i, x in enumerate(b):
            out[i] += x
    return out


def mix_at(out, buf, offset, g=1.0):
    """Add buf into out starting at sample offset (out grows if needed)."""
    end = offset + len(buf)
    if end > len(out):
        out.extend([0.0] * (end - len(out)))
    for i, x in enumerate(buf):
        out[offset + i] += x * g
    return out


def silence(n):
    return [0.0] * n


def seq(*parts):
    """Concatenate (buffer, gap_secs) pieces; a plain buffer has no gap."""
    out = []
    for p in parts:
        if isinstance(p, tuple):
            mix_at(out, p[0], len(out) + secs(p[1]))
        else:
            out.extend(p)
    return out


def pluck(freq, dur, bright=0.5, decay=0.996, seed=0):
    """Karplus-Strong string. bright 0..1: how sharp the attack is."""
    n = secs(dur)
    p = max(2, int(RATE / freq))
    rng = random.Random(seed or int(freq * 7))
    ring = [rng.uniform(-1, 1) for _ in range(p)]
    y = 0.0
    a = 0.15 + 0.85 * bright
    for i in range(p):                            # darker excitation for duller strings
        y += a * (ring[i] - y)
        ring[i] = y
    out = [0.0] * n
    idx = 0
    h = decay * 0.5
    for i in range(n):
        cur = ring[idx]
        out[i] = cur
        nxt = idx + 1 if idx + 1 < p else 0
        ring[idx] = h * (cur + ring[nxt])
        idx = nxt
    return out


def limit(buf, ceiling=0.9):
    """Scale a finished sound down if it would clip (never up)."""
    m = max((abs(x) for x in buf), default=0)
    return gain(buf, ceiling / m) if m > ceiling else buf


def normalize(buf, peak=0.95):
    m = max((abs(x) for x in buf), default=0) or 1.0
    return [x * peak / m for x in buf]


# ------------------------------------------------------------ instruments ---
# Each instrument: (midi, note_secs) -> buffer. Tails ring past the note length where it sounds natural.
def i_pluck(m, d):
    return env(pluck(midi_hz(m), d + 0.6, bright=0.75, decay=0.995), 0.001, None, 0.08)


def i_oud(m, d):
    f = midi_hz(m)
    b = pluck(f, d + 0.5, bright=0.35, decay=0.993)
    b = add(b, gain(pluck(f * 1.003, d + 0.5, bright=0.3, decay=0.992, seed=int(f * 13)), 0.6))   # double course
    return env(normalize(b, 0.9), 0.002, None, 0.08)


def i_guitar(m, d):
    return env(pluck(midi_hz(m), d + 0.7, bright=0.55, decay=0.997), 0.001, None, 0.1)


def i_harp(m, d):
    return env(pluck(midi_hz(m), d + 1.2, bright=0.45, decay=0.998), 0.002, None, 0.15)


def i_marimba(m, d):
    f = midi_hz(m)
    n = secs(min(d + 0.5, 1.2))
    b = add(env(osc(SINE, n, f), 0.002, 0.35), gain(env(osc(SINE, n, f * 3.93), 0.001, 0.05), 0.35),
            gain(env(osc(SINE, n, f * 10.1), 0.0005, 0.012), 0.12))
    return b


def i_flute(m, d):
    f = midi_hz(m)
    n = secs(d + 0.12)
    tone = env(osc(FLUTE, n, f, vib=0.006, vib_rate=5.2), 0.07, None, 0.14)
    breath = env(gain(bandpass(noise(n, m), f * 0.8, f * 2.5), 0.25), 0.03, 0.12, 0.1)
    return add(tone, breath)


def i_whistle(m, d):
    n = secs(d + 0.15)
    return env(osc(SINE, n, midi_hz(m), vib=0.012, vib_rate=6.0), 0.04, None, 0.18)


def i_lead(m, d):
    n = secs(d + 0.08)
    return env(lowpass(osc(SQUARE, n, midi_hz(m)), 2400, 900), 0.004, 0.45, 0.06)


def i_reed(m, d):
    """Nasal double-reed (mizmar-ish) for the desert themes."""
    n = secs(d + 0.08)
    return env(lowpass(osc(REED, n, midi_hz(m), vib=0.008, vib_rate=5.0), 2600), 0.03, None, 0.08)


def i_bass(m, d):
    n = secs(d + 0.05)
    f = midi_hz(m)
    b = add(osc(TRI, n, f), gain(osc(SAW, n, f), 0.25))
    return env(lowpass(b, 900), 0.004, 0.6, 0.05)


def i_pad(m, d):
    f = midi_hz(m)
    n = secs(d + 0.6)
    b = add(osc(PAD, n, f * 0.997), osc(PAD, n, f * 1.004, phase=0.3))
    return env(b, min(0.8, d * 0.4), None, 0.6)


def i_bell(m, d):
    f = midi_hz(m)
    n = secs(d + 1.0)
    return add(env(osc(SINE, n, f), 0.002, 0.7), gain(env(osc(SINE, n, f * 2.76), 0.001, 0.25), 0.4),
               gain(env(osc(SINE, n, f * 5.40), 0.001, 0.08), 0.2))


# drums ignore the pitch: the token names the drum
def d_kick(_m=0, _d=0):
    n = secs(0.35)
    return env(osc(SINE, n, 150, 42), 0.001, 0.12)


def d_snare(_m=0, _d=0):
    n = secs(0.22)
    return add(gain(env(highpass(noise(n, 3), 1200), 0.001, 0.06), 0.8), gain(env(osc(SINE, n, 200, 160), 0.001, 0.04), 0.5))


def d_hat(_m=0, _d=0):
    return gain(env(highpass(noise(secs(0.08), 5), 6000), 0.0005, 0.018), 0.6)


def d_shaker(_m=0, _d=0):
    return gain(env(bandpass(noise(secs(0.12), 7), 3000, 8000), 0.012, 0.035), 0.7)


def d_dum(_m=0, _d=0):
    n = secs(0.4)
    return add(env(osc(SINE, n, 115, 78), 0.001, 0.16), gain(env(lowpass(noise(n, 9), 900), 0.001, 0.015), 0.4))


def d_tak(_m=0, _d=0):
    n = secs(0.15)
    return add(gain(env(osc(SINE, n, 520, 430), 0.0005, 0.03), 0.6), gain(env(bandpass(noise(n, 11), 1500, 5000), 0.0005, 0.02), 0.7))


def d_tom(_m=0, _d=0):
    n = secs(0.4)
    return env(osc(SINE, n, 190, 110), 0.001, 0.14)


INSTRUMENTS = dict(pluck=i_pluck, oud=i_oud, guitar=i_guitar, harp=i_harp, marimba=i_marimba, flute=i_flute,
                   whistle=i_whistle, lead=i_lead, reed=i_reed, bass=i_bass, pad=i_pad, bell=i_bell)
DRUMS = dict(k=d_kick, s=d_snare, h=d_hat, x=d_shaker, D=d_dum, T=d_tak, t=d_tom)


# ---------------------------------------------------------------- effects ---
# Effects are kept soft: sine / triangle / marimba tones instead of buzzy squares, noise filtered below
# the harsh top end, and every sound levelled to a loudness target (SFX below) so nothing jumps out.
def loudness(buf, win=0.04):
    """Loudest short-window RMS: how loud a sound feels (a better guide than its peak)."""
    w = max(1, secs(win))
    best = 0.0
    for s in range(0, max(1, len(buf) - w + 1), max(1, w // 2)):
        seg = buf[s:s + w]
        best = max(best, sum(x * x for x in seg) / len(seg))
    return math.sqrt(best)


def level(buf, target):
    """Scale a finished sound to a loudness target, then keep it from clipping."""
    l = loudness(buf)
    return limit(gain(buf, target / l) if l > 1e-6 else buf)


def fx_blip(f=880, d=0.05, table=SINE):
    return env(lowpass(osc(table, secs(d), f), 2500), 0.003, None, 0.025)


def fx_arp(notes, step=0.06, inst=i_marimba, d=0.12, g=1.0):
    out = []
    for i, m in enumerate(notes):
        mix_at(out, inst(m, d), secs(i * step), g)
    return out


def notes(*names):
    return [note(x) for x in names]


def fx_whoosh(d=0.25, lo=600, hi=3000, seed=2):
    n = secs(d)
    return env(lowpass(highpass(noise(n, seed), 300), lo, hi), d * 0.4, None, d * 0.5)


def fx_hiss(d=0.5, seed=21, top=5500):
    """Snake hiss: airy noise that swells and fades (kept below the shrill top end)."""
    return env(bandpass(noise(secs(d), seed), 1800, top), 0.06, None, d * 0.5, power=0.7)


def fx_thud(f0=140, f1=55, d=0.25):
    n = secs(d)
    return add(env(osc(SINE, n, f0, f1), 0.002, d * 0.35), gain(env(lowpass(noise(n, 4), 600), 0.001, 0.03), 0.5))


def fx_clang(f=520, d=0.9):
    """Metallic hit: inharmonic partials, with the click softened."""
    n = secs(d)
    parts = [(1, 1, 0.35), (2.41, 0.5, 0.2), (3.77, 0.3, 0.1), (5.93, 0.15, 0.05)]
    b = add(*[gain(env(osc(SINE, n, f * k), 0.001, tau), a) for k, a, tau in parts])
    click = gain(env(lowpass(noise(secs(0.03), 8), 3000), 0.0005, 0.006), 0.4)
    return add(normalize(b, 0.8), click)


def fx_bite(hard=False):
    snap = gain(env(lowpass(highpass(noise(secs(0.06), 31), 1200), 4500), 0.001, 0.012), 0.8)
    crunch = gain(env(lowpass(noise(secs(0.12), 32), 2000), 0.001, 0.03), 0.5)
    out = add(snap, crunch, gain(fx_thud(200, 90, 0.15), 0.6))
    if hard:                                          # venom: a heavier thump and a falling groan
        groan = env(lowpass(osc(TRI, secs(0.45), 330, 150), 1200), 0.02, None, 0.15, power=1.0)
        out = add(out, gain(fx_thud(110, 45, 0.35), 0.8), mix_at([], gain(groan, 0.5), secs(0.05)))
    return out


def fx_hurt(heavy=False):
    """Taking a hit from a boss: a body thud and a short 'oof'."""
    oof = env(lowpass(osc(TRI, secs(0.25), 300 if heavy else 380, 170), 1000), 0.01, None, 0.08, power=1.0)
    return add(fx_thud(120 if heavy else 160, 45, 0.35 if heavy else 0.22), gain(oof, 0.6))


def fx_rustle(d=0.35, seed=51, top=5000):
    """Cloth / sack / leaf rustle: grains of band-passed noise."""
    n = secs(d)
    base = bandpass(noise(n, seed), 900, top)
    rng = random.Random(seed)
    g = [0.0] * n
    for _ in range(int(9 * d / 0.35)):
        c = rng.randrange(n)
        w = secs(rng.uniform(0.01, 0.04))
        for i in range(max(0, c - w), min(n, c + w)):
            g[i] = max(g[i], 1 - abs(i - c) / w)
    return env([x * y for x, y in zip(base, g)], 0.01, None, 0.05)


def fx_bag(rare=False):
    """Into the sack: a rustle, then a soft chime for the points."""
    chime = fx_arp(notes("G5", "C6", "E6") if rare else notes("G5", "C6"), 0.07, i_bell if rare else i_marimba, 0.15)
    return add(fx_rustle(0.35), mix_at([], gain(chime, 0.7), secs(0.22)))


def fx_bonus():
    return add(fx_rustle(0.35), mix_at([], fx_arp(notes("C5", "E5", "G5", "C6", "E6", "G6"), 0.06, i_bell, 0.15),
                                       secs(0.2)))


def fx_squeak():
    """A caught rodent: two quick squeaks."""
    out = []
    for i, f in enumerate((1700, 2100)):
        mix_at(out, env(osc(SINE, secs(0.07), f, f * 1.35, vib=0.03, vib_rate=30), 0.005, None, 0.03), secs(i * 0.1))
    return out


def fx_croak():
    """A caught frog: a two-part 'rib-bit'."""
    out = []
    for i, f in enumerate((210, 180)):
        b = lowpass(osc(TRI, secs(0.11), f, vib=0.25, vib_rate=45), 900)
        mix_at(out, env(b, 0.01, None, 0.04), secs(i * 0.16))
    return out


def fx_gong():
    f = 98
    n = secs(2.4)
    parts = [(1, 1, 1.2), (1.52, 0.4, 0.8), (2.03, 0.3, 0.6), (2.61, 0.15, 0.35)]
    return add(*[gain(env(osc(SINE, n, f * k), 0.03, tau), a) for k, a, tau in parts])


def fx_rumble(d=1.4):
    return env(lowpass(noise(secs(d), 61), 150), 0.25, None, 0.6)


def fx_horn():
    """Hunters' horn: two blasts of a mellow brassy tone."""
    def blast(d):
        n = secs(d)
        return env(lowpass(add(osc(SAW, n, 233, vib=0.01, vib_rate=4), gain(osc(SAW, n, 349.5), 0.6)), 1000),
                   0.08, None, 0.15)
    return seq(blast(0.35), (blast(0.7), 0.12))


def fx_snort():
    return env(lowpass(noise(secs(0.45), 71), 350, 1200), 0.02, None, 0.2, power=1.0)


def fx_dizzy():
    out = []
    for i, f in enumerate((1500, 1800, 1600, 1950)):
        mix_at(out, env(osc(SINE, secs(0.09), f, f * 1.2), 0.005, None, 0.03), secs(i * 0.11))
    return out


def fx_door():
    creak = gain(env(lowpass(osc(TRI, secs(0.4), 170, 230, vib=0.05, vib_rate=27), 1000), 0.05, None, 0.1), 0.4)
    return seq(creak, fx_thud(160, 70, 0.2))


def fx_inject():
    psst = gain(env(bandpass(noise(secs(0.3), 41), 2000, 5000), 0.04, None, 0.15, power=0.8), 0.4)
    return seq(gain(fx_blip(1320, 0.04), 0.5), (psst, 0.02), fx_arp(notes("G5", "D6"), 0.08, i_bell, 0.2, 0.6))


def fx_talk(f):
    return env(osc(SINE, secs(0.03), f, f * 1.05), 0.004, None, 0.015)


# name: (make, loudness target). Targets set the mix between effects: UI and voices sit low, hits and
# bites a little above the rest. Change a target here to make one effect louder or quieter.
SFX = {
    "ui_move": (lambda: fx_blip(880, 0.05), 0.07),
    "ui_select": (lambda: fx_arp(notes("A5", "E6"), 0.06), 0.09),
    "type": (lambda: fx_blip(1400, 0.025), 0.05),
    "erase": (lambda: fx_blip(700, 0.03), 0.05),
    "deny": (lambda: fx_arp(notes("E4", "C4"), 0.09), 0.08),
    "page": (lambda: fx_whoosh(0.22, 1200, 3500, seed=81), 0.08),
    "talk_mentor": (lambda: fx_talk(640), 0.04),
    "talk_friend": (lambda: fx_talk(430), 0.04),
    "talk_you": (lambda: fx_talk(530), 0.04),
    "pickup": (lambda: fx_arp(notes("E5", "A5", "E6"), 0.05), 0.13),
    "door": (fx_door, 0.12),
    "plop": (lambda: env(osc(SINE, secs(0.15), 300, 800), 0.003, 0.04), 0.1),
    "feed": (lambda: add(fx_rustle(0.3, 90, 2500), mix_at([], fx_arp(notes("G5", "C6"), 0.07), secs(0.3))), 0.12),
    # animals: only heard once they're caught
    "snake_angry": (fx_hiss, 0.16),
    "snake_calm": (lambda: fx_hiss(0.25, 22, 4500), 0.09),
    "squeak": (fx_squeak, 0.09),
    "croak": (fx_croak, 0.12),
    "pin": (lambda: add(fx_thud(300, 120, 0.12), gain(fx_clang(1400, 0.15), 0.25)), 0.15),
    "bite": (fx_bite, 0.19),
    "bite_hard": (lambda: fx_bite(True), 0.22),
    "squeeze": (lambda: env(lowpass(osc(SAW, secs(0.6), 90, 70, vib=0.08, vib_rate=11), 450), 0.05, None, 0.2), 0.14),
    "tap": (lambda: env(osc(TRI, secs(0.08), 600, 900), 0.004, None, 0.03), 0.06),
    "free": (lambda: add(fx_whoosh(0.3, 800, 3000), fx_arp(notes("G5", "C6"), 0.07)), 0.13),
    "let_go": (lambda: fx_whoosh(0.25, 700, 2500, seed=14), 0.07),
    "bag": (fx_bag, 0.13),
    "bag_rare": (lambda: fx_bag(True), 0.15),
    "bonus": (fx_bonus, 0.16),
    "heal": (lambda: fx_arp(notes("C5", "E5", "G5", "C6"), 0.07, i_bell, 0.2), 0.13),
    "inject": (fx_inject, 0.12),
    "trap": (lambda: add(fx_clang(380, 0.8), fx_thud(200, 80, 0.15)), 0.2),
    "unlock": (lambda: add(gain(fx_clang(900, 0.15), 0.5), mix_at([], fx_arp(notes("C6", "G6"), 0.07), secs(0.12))), 0.12),
    "horn": (fx_horn, 0.15),
    "cage": (lambda: add(fx_clang(260, 1.1), mix_at([], gain(fx_clang(300, 0.8), 0.6), secs(0.18))), 0.17),
    "night": (fx_gong, 0.11),
    "cave": (lambda: add(fx_rumble(1.6), mix_at([], gain(fx_gong(), 0.6), secs(0.4))), 0.15),
    "friend": (lambda: fx_arp(notes("G4", "B4", "D5", "G5"), 0.08, i_guitar, 0.3), 0.12),
    "swing": (lambda: fx_whoosh(0.18, 1000, 3500, seed=17), 0.09),
    "hit": (lambda: fx_thud(180, 70, 0.2), 0.17),
    "boss_hit": (lambda: add(fx_thud(120, 45, 0.35), gain(fx_clang(700, 0.2), 0.3)), 0.21),
    "hurt": (fx_hurt, 0.16),
    "hurt_big": (lambda: fx_hurt(True), 0.21),
    "squish": (lambda: add(gain(env(lowpass(noise(secs(0.2), 91), 800), 0.002, 0.05), 0.8),
                           env(osc(SINE, secs(0.15), 300, 700), 0.003, 0.04)), 0.12),
    "lunge": (lambda: fx_whoosh(0.3, 600, 2500, seed=19), 0.13),
    "charge": (lambda: add(fx_rumble(0.9), gain(fx_snort(), 0.7)), 0.19),
    "dizzy": (fx_dizzy, 0.07),
}


# --------------------------------------------------------------- ambience ---
# A scene's ambience = an optional quiet looping bed + random one-shot events (wind gusts, birds) that
# come and go at random gaps and random stereo positions, so nothing drones on all the time.
def _loopable(buf, fade=0.3):
    """Crossfade the end into the start so the loop has no click."""
    f = secs(fade)
    head, body = buf[:f], buf[f:]
    for i in range(f):
        k = i / f
        body[len(body) - f + i] = body[len(body) - f + i] * (1 - k) + head[i] * k
    return body


def amb_crickets(d=4.0, seed=111, pitches=((4300, 0.38), (5100, 0.55), (3900, 0.9))):
    n = secs(d + 0.3)
    out = gain(lowpass(noise(n, seed), 250), 0.25)           # soft night air
    rng = random.Random(seed)
    for f, rate in pitches:
        chirp = env(osc(SINE, secs(0.016), f), 0.002, None, 0.006)
        t = rng.uniform(0, 0.3)
        while t < d:
            for j in range(3):                                # a cricket chirps in pulses of 3
                mix_at(out, chirp, secs(t + j * 0.028), 0.07)
            t += rate * rng.uniform(0.85, 1.15)
    return _loopable(out[:n])


def amb_insects(d=5.0):
    return amb_crickets(d, 121, ((3600, 0.47), (4700, 0.7)))


def amb_engine(d=3.0):
    n = secs(d + 0.3)
    rumble = lowpass(add(osc(SAW, n, 46), gain(osc(SAW, n, 69.3), 0.5)), 250)
    road = gain(lowpass(noise(n, 141), 500), 0.6)
    return _loopable(add(rumble, road))


def amb_jet(d=4.0):
    n = secs(d + 0.3)
    return _loopable(add(lowpass(highpass(noise(n, 151), 200), 1200), gain(osc(SINE, n, 110), 0.1)))


def ev_gust(seed):
    """One gust of wind: swells in, the tone brightens with it, then dies away."""
    rng = random.Random(seed)
    d = rng.uniform(3.0, 5.5)
    n = secs(d)
    src = noise(n, seed)
    out = [0.0] * n
    y = 0.0
    lo, hi = rng.uniform(120, 200), rng.uniform(450, 800)
    peak = rng.uniform(0.35, 0.6)                             # where in the gust it's strongest
    for i in range(n):
        t = i / n
        e = (t / peak if t < peak else (1 - t) / (1 - peak)) ** 1.6
        a = 1 - math.exp(-TAU * (lo + (hi - lo) * e) / RATE)
        y += a * (src[i] - y)
        out[i] = y * e
    return out


def ev_birds(seed):
    """A short bird call: a few chirps with its own pitch and rhythm."""
    rng = random.Random(seed)
    out = []
    f = rng.uniform(2200, 3400)
    up = rng.uniform(1.1, 1.45)
    t = 0.0
    for _ in range(rng.randint(2, 5)):
        tw = env(osc(SINE, secs(rng.uniform(0.05, 0.09)), f, f * up), 0.006, None, 0.02)
        mix_at(out, tw, secs(t))
        t += rng.uniform(0.09, 0.16)
    return out


AMBIENT_BEDS = dict(crickets=amb_crickets, insects=amb_insects, engine=amb_engine, jet=amb_jet)
AMBIENT_EVENTS = {f"gust{i}": (lambda i=i: ev_gust(200 + i)) for i in range(4)}
AMBIENT_EVENTS.update({f"birds{i}": (lambda i=i: ev_birds(300 + i)) for i in range(4)})
AMBIENT_EVENTS.update({f"leaves{i}": (lambda i=i: fx_rustle(1.8, 400 + i, 2500)) for i in range(2)})
# loudness targets (the ambient slider scales them all)
AMBIENT_LEVEL = dict(crickets=0.05, insects=0.045, engine=0.09, jet=0.07, gust=0.08, birds=0.05, leaves=0.04)

GUSTS = tuple(f"gust{i}" for i in range(4))
BIRDS = tuple(f"birds{i}" for i in range(4))
LEAVES = ("leaves0", "leaves1")
# scene -> (bed, [(event names, shortest gap, longest gap secs)])
AMBIENT_SCENES = {
    "desert_day": (None, [(GUSTS, 6, 16)]),
    "desert_night": ("crickets", [(GUSTS, 14, 32)]),
    "forest_day": (None, [(BIRDS, 4, 11), (LEAVES, 9, 20)]),
    "forest_night": ("insects", [(LEAVES, 14, 30)]),
    "drive": ("engine", []),
    "flight": ("jet", []),
}


# ------------------------------------------------------------------ music ---
# A track: bpm, steps (16th notes) and voices. A voice is (instrument, pattern, gain, stretch): the pattern is
# whitespace-separated tokens, one per `stretch` sixteenths: a note name ('D4', 'F#3'), '.' rest, '-' hold the
# previous note; for the 'drums' instrument each token is a drum (k s h x D T t, see DRUMS). '|' is ignored.
# Every voice loops on its own length, so a 1-bar drum groove runs under an 8-bar melody.
TRACKS = {
    # D hijaz (D Eb F# G A Bb C): mysterious and warm, like the desert at dusk
    "title": dict(bpm=74, level=1.1, voices=[
        ("oud", "D4 - Eb4 F#4 G4 - F#4 Eb4 | D4 - - - . . A3 - | D4 - Eb4 F#4 A4 - G4 F#4 | G4 - - - . . . . |"
                "A4 - Bb4 A4 G4 - F#4 G4 | A4 - G4 F#4 Eb4 - - . | F#4 G4 F#4 Eb4 D4 - Eb4 - | D4 - - - - - . .",
         0.42, 2),
        ("pad", "D3 - G2 - D3 - C3 D3", 0.16, 16),
        ("pad", "A3 - D3 - A3 - G3 A3", 0.10, 16),
        ("drums", "D . . T . . T . D . T . . . T .", 0.32, 2),
    ]),
    # cozy C major with marimba at home
    "house": dict(bpm=100, level=0.85, voices=[
        ("marimba", "E5 . G5 . C6 - G5 . | A5 - G5 E5 F5 - D5 . | E5 . G5 . C6 - D6 . | C6 - - - . . G5 . |"
                    "F5 - A5 . G5 - E5 . | D5 - E5 F5 E5 - C5 . | D5 . E5 . G5 - B4 . | C5 - - - . . . .", 0.5, 2),
        ("marimba", "C4 E4 G4 E4 | A3 C4 F4 C4 | C4 E4 G4 E4 | B3 D4 G4 D4 | A3 C4 F4 C4 | C4 E4 G4 E4 |"
                    "B3 D4 G4 D4 | C4 E4 G4 C5", 0.22, 4),
        ("bass", "C3 . G2 . | F2 . C3 . | C3 . G2 . | G2 . D3 . | F2 . C3 . | C3 . G2 . | G2 . B2 . | C3 . G2 .",
         0.38, 4),
        ("drums", "x . x x x . x x", 0.25, 2),
    ]),
    # stage 1 - Asia desert: oud and darbuka in D hijaz
    "stage0": dict(bpm=92, level=1.25, voices=[
        ("oud", "D4 D4 Eb4 D4 F#4 - G4 . | A4 - G4 F#4 Eb4 - D4 . | D4 D4 Eb4 D4 F#4 - G4 . | A4 Bb4 A4 G4 A4 - - . |"
                "C5 - Bb4 A4 Bb4 - A4 G4 | A4 - G4 F#4 G4 - F#4 Eb4 | F#4 - Eb4 D4 Eb4 - C4 Eb4 | D4 - - - . . . .",
         0.4, 2),
        ("oud", "D3 . D3 . | D3 . A2 . | D3 . D3 . | D3 . A2 . | G2 . G2 . | D3 . D3 . | C3 . C3 . | D3 . A2 .",
         0.3, 4),
        ("pad", "D3 - D3 - G2 - D3 -", 0.13, 16),
        ("drums", "D . T . . T D . . . T . D . T T", 0.34, 1),
        ("reed", ". . . . . . . . . . . . . . . . . . . . . . . . A4 - - - G4 F#4 G4 - | A4 - - - - - . . "
                 ". . . . . . . .", 0.13, 2),
    ]),
    # stage 2 - Africa rainforest: marimba ostinato, flute, shaker and toms
    "stage1": dict(bpm=112, level=0.62, voices=[
        ("marimba", "C5 . G4 . A4 . C5 . D5 . C5 . A4 . G4 . | E4 . G4 . A4 . G4 . C5 . A4 . G4 . E4 .", 0.36, 1),
        ("flute", ". . . . . . . . | E5 - G5 - A5 - G5 E5 | D5 - - - C5 - - - | . . . . . . . . |"
                  "G5 - A5 - C6 - A5 G5 | E5 - D5 - E5 - - - | . . . . . . . . | D5 - E5 G5 E5 - C5 -", 0.3, 2),
        ("bass", "A2 - . A2 . . C3 . | G2 - . G2 . . E2 .", 0.4, 2),
        ("drums", "x . x x x . x x x . x x x . x x", 0.2, 1),
        ("drums", "k . . t . . k . . . t . k . t .", 0.38, 1),
    ]),
    # stage 3 - Europe forest: a lilting 6/8 in D dorian, flute over a harp
    "stage2": dict(bpm=88, level=0.82, voices=[
        ("flute", "D5 - E5 F5 - G5 | A5 - - G5 F5 E5 | D5 - E5 F5 - A5 | G5 - - E5 - - |"
                  "F5 - G5 A5 - C6 | B5 - A5 G5 - E5 | F5 - E5 D5 - C5 | D5 - - - - -", 0.3, 2),
        ("harp", "D3 A3 D4 F4 D4 A3 | D3 A3 D4 F4 D4 A3 | D3 A3 D4 F4 D4 A3 | C3 G3 C4 E4 C4 G3 |"
                 "F3 C4 F4 A4 F4 C4 | G3 D4 G4 B4 G4 D4 | C3 G3 C4 E4 C4 G3 | D3 A3 D4 F4 D4 A3", 0.3, 2),
        ("pad", "D3 - - C3 F3 G3 C3 D3", 0.1, 12),
        ("drums", "t . . x . . t . . x . x", 0.22, 2),
    ]),
    # stage 4 - America desert: a lonely western whistle over a galloping guitar
    "stage3": dict(bpm=84, level=1.07, voices=[
        ("whistle", "E5 - - - G5 - A5 - | B5 - - - - - . . | A5 - G5 - E5 - D5 - | E5 - - - - - . . |"
                    "E5 - - - G5 - A5 - | B5 - D6 - B5 - A5 - | G5 - A5 - G5 - E5 - | E5 - - - - - . .", 0.22, 2),
        ("guitar", "E2 . E2 E2 B2 . E2 E2 E2 . E2 E2 B2 . G2 . | E2 . E2 E2 B2 . E2 E2 E2 . E2 E2 B2 . G2 . |"
                   "D2 . D2 D2 A2 . D2 D2 D2 . D2 D2 A2 . F#2 . | B1 . B1 B1 F#2 . B1 B1 B1 . B1 B1 F#2 . A2 .",
         0.36, 1),
        ("guitar", "E3 - - - - - - - | G3 - - - - - - - | D3 - - - - - - - | B2 - - - - - - - ", 0.18, 2),
        ("drums", "k . . . x . . . k . k . x . . .", 0.26, 1),
    ]),
    # bosses: fast E hijaz with driving bass and drums
    "boss": dict(bpm=144, level=0.73, voices=[
        ("lead", "E4 - F4 G#4 A4 - G#4 F4 | E4 - - - B4 - - - | C5 - B4 A4 G#4 - A4 B4 | E4 - - - . . E5 . |"
                 "E5 - D5 C5 B4 - C5 B4 | A4 - G#4 F4 E4 - - - | F4 G#4 A4 B4 C5 B4 A4 G#4 | E4 - - - . . . .",
         0.22, 2),
        ("bass", "E2 E2 E3 E2 E2 E3 E2 E2 F2 F2 F3 F2 E2 E2 E3 E2", 0.36, 1),
        ("drums", "k . h . s . h k k . h . s . h h", 0.4, 1),
        ("drums", "D . T T . T D . D . T T . T T T", 0.22, 1),
    ]),
    # on the road: bright G major
    "travel": dict(bpm=124, level=1.12, voices=[
        ("pluck", "G4 B4 D5 B4 G4 B4 D5 B4 | C4 E4 G4 E4 C4 E4 G4 E4 | D4 F#4 A4 F#4 D4 F#4 A4 F#4 |"
                  "G4 B4 D5 B4 G4 D5 G5 .", 0.3, 2),
        ("bell", "D5 - E5 - G5 - - - | E5 - - - D5 - - - | F#5 - - - A5 - G5 F#5 | G5 - - - - - . .", 0.18, 2),
        ("bass", "G2 . D3 . | C3 . G2 . | D3 . A2 . | G2 . D3 .", 0.38, 4),
        ("drums", "k h s h k k s h", 0.3, 2),
    ]),
}

# Stingers: (bpm, [(instrument, note, start_beat, beats, gain)])
JINGLES = {
    "clear": (120, [("marimba", "C5", 0, 0.5, 0.5), ("marimba", "E5", 0.5, 0.5, 0.5), ("marimba", "G5", 1, 0.5, 0.5),
                    ("bell", "C6", 1.5, 2, 0.4), ("pluck", "C4", 1.5, 2, 0.35), ("pluck", "G4", 1.5, 2, 0.3),
                    ("pluck", "E4", 1.5, 2, 0.3), ("bass", "C3", 1.5, 2, 0.35)]),
    "won": (132, [("lead", "G4", 0, 0.33, 0.3), ("lead", "G4", 0.33, 0.33, 0.3), ("lead", "G4", 0.66, 0.34, 0.3),
                  ("lead", "C5", 1, 1, 0.32), ("lead", "G4", 2, 0.5, 0.3), ("lead", "C5", 2.5, 0.5, 0.3),
                  ("lead", "E5", 3, 2, 0.34), ("bell", "C6", 3, 3, 0.3), ("pluck", "C4", 3, 3, 0.3),
                  ("pluck", "E4", 3, 3, 0.25), ("pluck", "G4", 3, 3, 0.25), ("bass", "C3", 3, 3, 0.4),
                  ("bass", "G2", 1, 1, 0.35), ("bass", "E2", 2, 1, 0.35)]),
    "dead": (70, [("flute", "E4", 0, 1, 0.35), ("flute", "Eb4", 1, 1, 0.35), ("flute", "D4", 2, 1, 0.35),
                  ("flute", "C#4", 3, 3, 0.35), ("pad", "A2", 3, 3, 0.3), ("bass", "A2", 3, 2, 0.35)]),
}


def parse_voice(pattern, stretch):
    """-> (length in 16ths, [(step, token, steps)])."""
    toks = pattern.replace("|", " ").split()
    events = []
    for i, t in enumerate(toks):
        if t == ".":
            continue
        if t == "-":
            if events:
                s, tok, n = events[-1]
                events[-1] = (s, tok, n + stretch)
            continue
        events.append((i * stretch, t, stretch))
    return len(toks) * stretch, events


class Track:
    def __init__(self, spec):
        self.step_secs = 60 / spec["bpm"] / 4
        self.level = spec.get("level", 1.0)                     # evens out loudness between tracks
        self.voices = []
        for inst, pattern, g, stretch in spec["voices"]:
            length, events = parse_voice(pattern, stretch)
            by_step = {}
            for step, tok, n in events:
                by_step.setdefault(step, []).append((tok, n))
            self.voices.append((inst, g, length, by_step))
        self.notes = {}                                         # (inst, token, steps) -> Sound

    def todo(self):
        """Notes this track still needs rendered: [(inst, token, steps, gain)]."""
        out = []
        for inst, g, _, by_step in self.voices:
            for evs in by_step.values():
                for tok, n in evs:
                    if (inst, tok, n) not in self.notes and (inst, tok, n, g) not in out:
                        out.append((inst, tok, n, g))
        return out

    def render_note(self, item, to_sound):
        inst, tok, n, g = item
        if (inst, tok, n) in self.notes:
            return
        buf = DRUMS[tok]() if inst == "drums" else INSTRUMENTS[inst](note(tok), n * self.step_secs)
        self.notes[(inst, tok, n)] = to_sound(gain(buf, g))

    def render(self, to_sound):
        for item in self.todo():
            self.render_note(item, to_sound)

    def hits(self, step):
        """Sounds that start on this 16th."""
        out = []
        for inst, _, length, by_step in self.voices:
            for tok, n in by_step.get(step % length, ()):
                out.append(self.notes.get((inst, tok, n)))
        return [s for s in out if s]


JINGLE_LEVEL = 0.14                               # a touch above the music tracks (~0.11), never a blast


def render_jingle_note(out, name, i):
    bpm, notes = JINGLES[name]
    beat = 60 / bpm
    inst, nm, start, beats, g = notes[i]
    return mix_at(out, INSTRUMENTS[inst](note(nm), beats * beat), secs(start * beat), g)


def render_jingle(name):
    out = []
    for i in range(len(JINGLES[name][1])):
        render_jingle_note(out, name, i)
    return level(out, JINGLE_LEVEL)


# ------------------------------------------------------------------ mixer ---
# Player settings (the in-game sound menu). Sliders are 0..1; the gain follows slider² so each step
# sounds like an even change in loudness. The defaults are the house mix: music sits under the effects.
DEFAULT_SETTINGS = dict(master=0.85, music=0.65, sfx=0.8, ambient=0.7, voices=True, muted=False,
                        lang="he")                # the game's language lives in the same settings file
SLIDERS = ("master", "music", "sfx", "ambient")


def curve(x):
    return x * x


class Audio:
    """The game's sound system. Everything is a no-op when there is no audio device (or SNAKES_MUTE=1).
    settings_path: JSON file the volume settings are loaded from and saved to (None = don't keep them)."""

    def __init__(self, enabled=True, settings_path=None):
        self.ok = False
        self.settings_path = settings_path
        self.settings = dict(DEFAULT_SETTINGS)
        self.load()
        self.music_name = self.scene = None
        self.music_level = 1.0                   # scene-driven music ducking (e.g. quieter at night)
        if not enabled or os.environ.get("SNAKES_MUTE") == "1":
            return
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(22050, -16, 2, 512)
            freq, size, chans = pygame.mixer.get_init()
        except pygame.error:
            return
        if size != -16:
            return
        global RATE
        RATE = freq
        self.chans = chans
        pygame.mixer.set_num_channels(40)
        pygame.mixer.set_reserved(RESERVED)
        self.voice_ch = [pygame.mixer.Channel(i) for i in range(MUSIC_CHANNELS)]
        self.bed_ch = [pygame.mixer.Channel(BED_A), pygame.mixer.Channel(BED_B)]
        self.event_ch = pygame.mixer.Channel(AMB_EVENT)
        self.sting_ch = pygame.mixer.Channel(STINGER)
        self.next_voice = 0
        self.bed_i, self.bed_gain = 0, 0.0
        self.event_pan, self.event_gain = 0.0, 0.0
        self.event_timers = []
        self.sfx = {name: self.to_sound(level(make(), target)) for name, (make, target) in SFX.items()}
        self.ambience = {}
        for name, make in list(AMBIENT_BEDS.items()) + list(AMBIENT_EVENTS.items()):
            self.ambience[name] = self.to_sound(level(make(), AMBIENT_LEVEL[name.rstrip("0123456789")]))
        self.tracks = {name: Track(spec) for name, spec in TRACKS.items()}
        self.tracks["title"].render(self.to_sound)          # needed right away; the rest warms up in update()
        self.backlog = [(t, item) for t in self.tracks.values() for item in t.todo()]
        self.jingles, self.jingle_parts = {}, {}
        for name, (_, parts) in JINGLES.items():           # jingles render note by note too
            self.backlog += [(None, (name, i)) for i in range(len(parts))]
        self.backlog.reverse()                              # pop() takes from the end: keep this order
        self.track = None
        self.pos = 0.0                            # seconds into the current track
        self.step = -1
        self.wait = 0.0                           # silence before the next track starts (after a fade out)
        self.ok = True

    def to_sound(self, buf):
        mono = array("h", [int(32767 * x) if -1 < x < 1 else (32767 if x > 0 else -32767) for x in buf])
        if self.chans == 1:
            return pygame.mixer.Sound(buffer=mono.tobytes())
        out = array("h", bytes(2 * len(mono) * self.chans))
        for k in range(self.chans):
            out[k::self.chans] = mono
        return pygame.mixer.Sound(buffer=out.tobytes())

    def warm_up(self, budget=0.004):
        """Render music notes in small slices (a few ms per frame) so startup stays fast and nothing hitches."""
        t0 = time.perf_counter()
        while self.backlog and time.perf_counter() - t0 < budget:
            track, item = self.backlog.pop()
            if track is None:
                name, i = item
                buf = render_jingle_note(self.jingle_parts.setdefault(name, []), name, i)
                if i == len(JINGLES[name][1]) - 1:
                    self.jingles.setdefault(name, self.to_sound(level(buf, JINGLE_LEVEL)))
                    del self.jingle_parts[name]
            else:
                track.render_note(item, self.to_sound)

    def _ensure(self, track):
        """A track is about to play: finish any of its notes the warm-up hasn't reached yet."""
        if track and track.todo():
            track.render(self.to_sound)

    # ------------------------------------------------------------ settings
    def load(self):
        if not self.settings_path:
            return
        try:
            with open(self.settings_path, encoding="utf-8") as fh:
                saved = json.load(fh)
        except (OSError, ValueError):
            return
        for k, v in saved.items():
            if k in SLIDERS and isinstance(v, (int, float)):
                self.settings[k] = min(1.0, max(0.0, float(v)))
            elif k in ("voices", "muted") and isinstance(v, bool):
                self.settings[k] = v
            elif k == "lang" and v in ("he", "en"):
                self.settings[k] = v

    def save(self):
        if not self.settings_path:
            return
        try:
            with open(self.settings_path, "w", encoding="utf-8") as fh:
                json.dump(self.settings, fh, indent=1)
        except OSError:
            pass

    def adjust(self, key, delta):
        """Move a slider by delta (0..1 range); returns the new value."""
        self.settings[key] = round(min(1.0, max(0.0, self.settings[key] + delta)), 2)
        if self.settings[key] > 0:
            self.settings["muted"] = False
        return self.settings[key]

    def gain(self, key):
        """Effective 0..1 gain of a bus: master x bus, on the loudness curve; 0 when muted."""
        s = self.settings
        return 0.0 if s["muted"] else curve(s["master"]) * curve(s[key])

    def toggle(self):
        """M: mute / unmute everything. Returns a label for the toast."""
        self.settings["muted"] = not self.settings["muted"]
        self.save()
        if self.ok and self.settings["muted"]:
            for ch in self.voice_ch + self.bed_ch + [self.event_ch, self.sting_ch]:
                ch.set_volume(0)
        return "הצלילים כבויים (M)" if self.settings["muted"] else "הצלילים פועלים (M)"

    # -------------------------------------------------------------- playing
    def play(self, name, volume=1.0):
        if not self.ok:
            return
        g = self.gain("sfx") * volume
        s = self.sfx.get(name)
        if s and g > 0:
            ch = s.play()
            if ch:
                ch.set_volume(min(1.0, g))

    def jingle(self, name):
        if not self.ok:
            return
        self._stop_music(200)
        self.music_name = name                      # hold the music off until the scene changes
        if name not in self.jingles:
            self.jingles[name] = self.to_sound(render_jingle(name))
        self.sting_ch.play(self.jingles[name])
        self.sting_ch.set_volume(min(1.0, self.gain("music") * MUSIC_BASE))

    def _stop_music(self, fade_ms):
        self.track = None
        for ch in self.voice_ch:
            ch.fadeout(fade_ms)

    def _free_voice(self):
        """An idle music channel, so long pad notes aren't cut off; the oldest one if all are busy."""
        for k in range(MUSIC_CHANNELS):
            i = (self.next_voice + k) % MUSIC_CHANNELS
            if not self.voice_ch[i].get_busy():
                break
        else:
            i = self.next_voice
        self.next_voice = (i + 1) % MUSIC_CHANNELS
        return self.voice_ch[i]

    def _set_scene(self, scene):
        """Swap the ambient bed (crossfade) and the random-event schedule."""
        self.scene = scene
        bed, events = AMBIENT_SCENES.get(scene, (None, []))
        self.bed_ch[self.bed_i].fadeout(1200)
        self.event_ch.fadeout(1500)
        if bed:
            self.bed_i ^= 1
            self.bed_ch[self.bed_i].play(self.ambience[bed], loops=-1, fade_ms=1200)
        self.bed_gain = 1.0 if bed else 0.0
        # first event comes a little sooner than the usual gap, so a scene doesn't open in silence
        self.event_timers = [[random.uniform(lo * 0.3, lo), names, lo, hi] for names, lo, hi in events]

    def _ambient_events(self, dt):
        for ev in self.event_timers:
            ev[0] -= dt
            if ev[0] > 0:
                continue
            names, lo, hi = ev[1], ev[2], ev[3]
            ev[0] = random.uniform(lo, hi)
            if self.event_ch.get_busy():
                continue                              # let the current gust / call finish
            self.event_pan = random.uniform(-0.7, 0.7)
            self.event_gain = random.uniform(0.6, 1.0)
            self.event_ch.play(self.ambience[random.choice(names)])

    def _apply_volumes(self):
        amb = self.gain("ambient") * AMBIENT_BASE
        self.bed_ch[self.bed_i].set_volume(min(1.0, amb * self.bed_gain))
        v = amb * self.event_gain
        self.event_ch.set_volume(min(1.0, v * min(1, 1 - self.event_pan)), min(1.0, v * min(1, 1 + self.event_pan)))
        level_ = self.track.level if self.track else 1.0
        mv = min(1.0, self.gain("music") * MUSIC_BASE * level_ * self.music_level)
        for ch in self.voice_ch:
            ch.set_volume(mv)
        self.sting_ch.set_volume(min(1.0, self.gain("music") * MUSIC_BASE))

    def update(self, dt, music=None, ambient=None, music_level=1.0):
        """Call every frame. music = track name, ambient = scene in AMBIENT_SCENES (or None)."""
        if not self.ok:
            return
        self.warm_up()
        self.music_level += (music_level - self.music_level) * min(1.0, dt * 2)
        if ambient != self.scene:
            self._set_scene(ambient)
        self._ambient_events(dt)
        if music != self.music_name and not (music is None and self.music_name in JINGLES):
            self.music_name = music
            self._stop_music(700)
            self.track = self.tracks.get(music)
            self._ensure(self.track)
            self.pos, self.step, self.wait = 0.0, -1, 0.5
        self._apply_volumes()
        if not self.track:
            return
        if self.wait > 0:
            self.wait -= dt
            return
        self.pos += dt
        now = int(self.pos / self.track.step_secs)
        while self.step < now:
            self.step += 1
            for s in self.track.hits(self.step):
                ch = self._free_voice()
                ch.play(s)
                ch.set_volume(min(1.0, self.gain("music") * MUSIC_BASE * self.track.level * self.music_level))
