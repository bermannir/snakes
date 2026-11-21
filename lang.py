"""
Language support. The game is written in Hebrew; English comes from lang_en.py, applied when text is drawn.

    tr(text)      -> the text in the current language (Hebrew passes straight through)
    set_lang(l)   -> "he" or "en"

Lookup order for a Hebrew string:
  1. EXACT       - the whole string (dialogue, labels, species facts...)
  2. TEMPLATES   - f-string patterns from main.py, '{}' marks a slot: the slots are captured and translated
                   too, so "{} בשק!" with a species name in it comes out fully English
  3. pieces      - "2. <text>", "<text>: " / "<text>! 5", and strings joined with " · ", ", ", " - "
                   are translated piece by piece
Anything still untranslated is shown in Hebrew; tests/english.py lists such strings.
"""
import re
from functools import lru_cache

from lang_en import EXACT, TEMPLATES

HEB = re.compile("[֐-׿]")
LANG = "he"
LANGS = ("he", "en")
missing = set()                       # Hebrew strings that had no translation (for the tests)


def set_lang(lang):
    global LANG
    LANG = lang if lang in LANGS else "he"


def rtl():
    return LANG == "he"


def _compile(template):
    parts = template.split("{}")
    rx = "(.*?)".join(re.escape(p.replace("{{", "{").replace("}}", "}")) for p in parts)
    return re.compile(rx + "$", re.S), len(parts) - 1


# longest literal text first, so a specific pattern wins over a general one
_TEMPLATES = sorted(((_compile(k), v) for k, v in TEMPLATES.items()),
                    key=lambda kv: -len(kv[0][0].pattern.replace("(.*?)", "")))
_SEPARATORS = (" · ", " | ", ", ", " - ")
_NUM_PREFIX = re.compile(r"^(\d+\.?\s+)(.+)$", re.S)              # "2. משחק חופשי"
_SUFFIX = re.compile(r"^(.+?)([:.!?]+(?:\s*\d+)?)$", re.S)        # "אורך:", "נפיחות! 5"


def tr(text):
    if LANG == "he" or not text or not HEB.search(text):
        return text
    return _tr(text)


@lru_cache(maxsize=8192)
def _tr(text):
    if text in EXACT:
        return EXACT[text]
    core = text.strip()
    if core != text and core in EXACT:                      # same text with extra spaces around it
        return text[:len(text) - len(text.lstrip())] + EXACT[core] + text[len(text.rstrip()):]
    for (rx, _), en in _TEMPLATES:
        m = rx.match(text)
        if m:
            return en.format(*[_tr(g) if HEB.search(g) else g for g in m.groups()])
    m = _NUM_PREFIX.match(text)
    if m:
        return m.group(1) + _tr(m.group(2))
    m = _SUFFIX.match(text)
    if m and m.group(1).strip() in EXACT:
        core = _tr(m.group(1))
        if m.group(2).startswith(".") and core[:1].islower():
            core = core[0].upper() + core[1:]                       # a sentence of its own
        return core + m.group(2)
    for sep in _SEPARATORS:
        if sep in text:
            return sep.join(_tr(p) if HEB.search(p) else p for p in text.split(sep))
    missing.add(text)
    return text
