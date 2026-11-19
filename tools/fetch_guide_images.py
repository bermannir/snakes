"""
Download real photos for the in-game snake guide book.

For every species in main.GUIDE this looks up the Wikipedia page, takes its lead photo
from Wikimedia Commons (all freely licensed), saves a 520px copy to assets/guide/ and
records photographer + licence in assets/guide/credits.json (shown under each photo).

Run once:  python tools/fetch_guide_images.py      (already-downloaded photos are skipped)
"""
import html
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "guide")
UA = {"User-Agent": "SnakesGuideBuilder/1.0 (educational hobby game)"}

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, ROOT)
import main  # noqa: E402  (only for the GUIDE table)


def fetch(url):
    """HTTPS GET via the system curl: it uses the OS certificate store (python.org builds on macOS often
    have no CA bundle installed), and certificates are still verified."""
    for attempt in range(5):                          # the servers throttle bursts: back off and retry
        out = subprocess.run(["curl", "-sSfL", "--max-time", "30", "-A", UA["User-Agent"], url],
                             capture_output=True)
        if out.returncode == 0:
            return out.stdout
        time.sleep(8 * (attempt + 1))
    raise RuntimeError(f"curl failed ({out.returncode}): {out.stderr.decode(errors='ignore').strip()[:120]}")


def get_json(url):
    return json.loads(fetch(url))


def slug(title):
    return re.sub(r"[^A-Za-z0-9]+", "_", title).strip("_").lower()


def plain(text):
    return html.unescape(re.sub(r"<[^>]+>", "", text or "")).strip()


def main_():
    os.makedirs(OUT, exist_ok=True)
    credits_path = os.path.join(OUT, "credits.json")
    credits = json.load(open(credits_path, encoding="utf-8")) if os.path.exists(credits_path) else {}
    for name, (title, *_rest) in main.GUIDE.items():
        if title in credits and os.path.exists(os.path.join(OUT, credits[title]["file"])):
            continue
        try:
            summ = get_json("https://en.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(title.replace(" ", "_")))
            src = (summ.get("originalimage") or summ.get("thumbnail") or {}).get("source")
            if not src:
                print("  no photo:", title)
                continue
            path = urllib.parse.urlparse(src).path
            if "/thumb/" in path:                           # thumbnail URL: .../thumb/a/ab/<File>/<N>px-<File>
                fname = urllib.parse.unquote(path.split("/")[-2])
            else:
                fname = urllib.parse.unquote(path.split("/")[-1])
            fname = re.sub(r"^\d+px-", "", fname)
            info = get_json("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(dict(
                action="query", titles="File:" + fname, prop="imageinfo", iiprop="url|extmetadata",
                iiurlwidth=520, redirects=1, format="json")))
            page = next(iter(info["query"]["pages"].values()))
            if "imageinfo" not in page:                  # not on Commons (e.g. a local non-free file): skip it
                print("  not on Commons:", title, fname)
                continue
            ii = page["imageinfo"][0]
            meta = ii.get("extmetadata", {})
            url = ii.get("thumburl") or ii["url"]
            ext = os.path.splitext(urllib.parse.urlparse(url).path)[1].lower()
            if ext not in (".jpg", ".jpeg", ".png"):
                ext = ".jpg"
            local = slug(title) + ext
            open(os.path.join(OUT, local), "wb").write(fetch(url))
            credits[title] = dict(file=local, artist=plain(meta.get("Artist", {}).get("value"))[:80] or "unknown",
                                  license=plain(meta.get("LicenseShortName", {}).get("value")) or "see source",
                                  source=ii.get("descriptionurl", ""))
            print(f"  ok  {title:34s} {credits[title]['license']:14s} {credits[title]['artist'][:40]}")
            json.dump(credits, open(credits_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            time.sleep(1.5)                                  # be polite to the Wikimedia servers
        except Exception as e:                               # keep going; the game falls back to a drawing
            print("  fail", title, "-", e)
    print(f"{len(credits)} photos in {OUT}")


if __name__ == "__main__":
    main_()
