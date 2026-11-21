"""Runs every other headless test with the game in English, then lists any Hebrew text that reached the
screen without a translation (see lang.py / lang_en.py). Screenshots land in the folder you pass in."""
import os, sys, runpy, glob
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SNAKES_LANG"] = "en"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import lang
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
skip = {"english.py", "audio.py"}
for path in sorted(glob.glob(os.path.join(HERE, "*.py"))):
    if os.path.basename(path) in skip:
        continue
    print("== running", os.path.basename(path), "in English")
    sys.argv = [path, OUT]
    runpy.run_path(path, run_name="__main__")
    assert lang.LANG == "en"
names = {"נוי"}                                           # player names typed by the tests are not translated
left = sorted(t for t in lang.missing if not any(n in t for n in names))    # a line that holds the name
print(f"\nuntranslated strings: {len(left)}")
for t in left:
    print("  ", repr(t))
assert not left, "some text is still in Hebrew"
print("OK: everything on screen is in English")
