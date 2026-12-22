"""Scenic reference photos of Warsaw from Wikimedia Commons (user approved, 22 Dec 2026) -> data/raw/ref_photos (not committed) + credits.json. py -3.8
Usage: ref_photos.py search "words" ... | ref_photos.py get "File name.jpg" ...      one request at a time, with pauses"""
import json, re, sys, time
from pathlib import Path
import requests
OUT = Path(__file__).resolve().parents[1] / "data/raw/ref_photos"; OUT.mkdir(parents=True, exist_ok=True)
A = "https://commons.wikimedia.org/w/api.php"; H = {"User-Agent": "photo-reference-search/1.0 (generic client)"}


def ask(**p):
    for k in range(3):
        r = requests.get(A, params=dict(action="query", format="json", prop="imageinfo|coordinates", iiprop="size|timestamp|url|extmetadata", iiextmetadatafilter="LicenseShortName|Artist|DateTimeOriginal", iiurlwidth=2560, **p), headers=H, timeout=25); j = r.json() if r.status_code == 200 else {}
        if "query" in j: return list(j["query"]["pages"].values())
        if r.status_code == 200 and "error" not in j: return []
        time.sleep(int(r.headers.get("retry-after", 6)) + 1)
    print("no answer", p.get("gsrsearch", "")); return []


txt = lambda m, k: re.sub("<[^>]+>", "", m.get(k, {}).get("value", "")).strip()
if sys.argv[1] == "search":
    seen = set()
    for t in sys.argv[2:]:
        for p in ask(generator="search", gsrsearch=t + " filetype:bitmap", gsrnamespace=6, gsrlimit=20):
            i = p["imageinfo"][0]; m = i.get("extmetadata", {}); d = txt(m, "DateTimeOriginal")[:16]; c = p.get("coordinates", [{}])[0]
            if p["title"] in seen or i["width"] < 1800 or i["timestamp"][:4] < "2020": continue
            seen.add(p["title"]); print(p["title"][5:100], d, i["width"], i["height"], txt(m, "LicenseShortName"), (round(c["lat"], 4), round(c["lon"], 4)) if c else "", sep=" | ", flush=True)
        time.sleep(3)
else:
    f = OUT / "credits.json"; K = json.loads(f.read_text("utf8")) if f.exists() else {}
    for t in sys.argv[2:]:
        for p in ask(titles="File:" + t):
            if "imageinfo" not in p: print("missing", t); continue
            i = p["imageinfo"][0]; m = i["extmetadata"]; c = p.get("coordinates", [{}])[0]; n = re.sub(r"\W+", "_", t.rsplit(".", 1)[0])[:60] + ".jpg"; b = requests.get(i.get("thumburl") or i["url"], headers=H, timeout=40)
            if b.status_code != 200 or not b.headers.get("content-type", "").startswith("image/"): print("failed", t, b.status_code); continue
            (OUT / n).write_bytes(b.content); K[n] = dict(title=t, page=i["descriptionurl"], artist=txt(m, "Artist"), licence=txt(m, "LicenseShortName"), date=txt(m, "DateTimeOriginal"), lat=c.get("lat"), lon=c.get("lon"), full=[i["width"], i["height"]]); f.write_text(json.dumps(K, indent=1, ensure_ascii=False), "utf8"); print("saved", n, round(len(b.content) / 1e6, 1), "MB", flush=True)
        time.sleep(3)
