"""Turn a folder of geotagged photos into a static site's data.

    uv run build.py --title "Portugal 2026"

Reads every image in ./photos, pulls GPS + date from EXIF, writes web-sized
images and thumbnails to ./docs/img, and writes ./docs/photos.json.
The site in ./docs is plain static files, ready for GitHub Pages.
"""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pycountry
import reverse_geocoder as rg
from PIL import Image, ImageOps
from pillow_heif import register_heif_opener

register_heif_opener()

ROOT = Path(__file__).parent
EXTS = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp", ".tif", ".tiff"}
GPS_IFD, EXIF_IFD = 0x8825, 0x8769
DATETIME_ORIGINAL, DATETIME = 36867, 306
FULL_PX, THUMB_PX = 1800, 480


def to_degrees(values, ref):
    d, m, s = (float(v) for v in values)
    deg = d + m / 60 + s / 3600
    return -deg if ref in ("S", "W") else deg


def read_meta(img):
    """Return (lat, lon, taken) from EXIF; any of them may be None."""
    exif = img.getexif()
    lat = lon = taken = None
    try:
        gps = exif.get_ifd(GPS_IFD)
        if gps and all(k in gps for k in (1, 2, 3, 4)):
            lat = to_degrees(gps[2], gps[1])
            lon = to_degrees(gps[4], gps[3])
            if lat == 0 and lon == 0:  # some cameras write 0,0 when there is no fix
                lat = lon = None
    except Exception:
        pass
    raw = exif.get_ifd(EXIF_IFD).get(DATETIME_ORIGINAL) or exif.get(DATETIME)
    if raw:
        try:
            taken = datetime.strptime(str(raw).strip(), "%Y:%m:%d %H:%M:%S")
        except ValueError:
            pass
    return lat, lon, taken


def country_name(cc):
    c = pycountry.countries.get(alpha_2=cc)
    return (getattr(c, "common_name", None) or c.name) if c else cc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--photos", default=str(ROOT / "photos"))
    ap.add_argument("--out", default=str(ROOT / "docs"))
    ap.add_argument("--title", default="Our trip")
    ap.add_argument("--force", action="store_true", help="re-make images that already exist")
    args = ap.parse_args()

    src, out = Path(args.photos), Path(args.out)
    (out / "img" / "full").mkdir(parents=True, exist_ok=True)
    (out / "img" / "thumb").mkdir(parents=True, exist_ok=True)

    files = sorted(p for p in src.rglob("*") if p.suffix.lower() in EXTS)
    if not files:
        raise SystemExit(f"No photos found in {src}. Copy some in and run again.")

    photos, no_gps = [], []
    for i, path in enumerate(files, 1):
        pid = hashlib.sha1(str(path.relative_to(src)).encode()).hexdigest()[:10]
        full, thumb = out / "img" / "full" / f"{pid}.jpg", out / "img" / "thumb" / f"{pid}.jpg"
        print(f"[{i}/{len(files)}] {path.name}")
        try:
            with Image.open(path) as img:
                lat, lon, taken = read_meta(img)
                if args.force or not (full.exists() and thumb.exists()):
                    im = ImageOps.exif_transpose(img).convert("RGB")
                    im.thumbnail((FULL_PX, FULL_PX))
                    im.save(full, quality=85, optimize=True)
                    im.thumbnail((THUMB_PX, THUMB_PX))
                    im.save(thumb, quality=80, optimize=True)
                with Image.open(full) as done:
                    w, h = done.size
        except Exception as e:
            print(f"   skipped ({e})")
            continue
        if lat is None:
            no_gps.append(path.name)
        photos.append({
            "id": pid, "name": path.name,
            "full": f"img/full/{pid}.jpg", "thumb": f"img/thumb/{pid}.jpg",
            "w": w, "h": h,
            "taken": taken.isoformat() if taken else None,
            "date": taken.date().isoformat() if taken else None,
            "lat": round(lat, 6) if lat is not None else None,
            "lon": round(lon, 6) if lon is not None else None,
            "city": None, "region": None, "country": None,
        })

    # Offline reverse geocoding (nearest known place from a bundled dataset)
    located = [p for p in photos if p["lat"] is not None]
    if located:
        hits = rg.search([(p["lat"], p["lon"]) for p in located], mode=1)
        for p, hit in zip(located, hits):
            p["city"], p["region"] = hit["name"], hit["admin1"]
            p["country"] = country_name(hit["cc"])

    photos.sort(key=lambda p: (p["taken"] is None, p["taken"] or "", p["name"]))
    data = {"title": args.title, "generated": datetime.now(timezone.utc).isoformat(), "photos": photos}
    (out / "photos.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"\nDone: {len(photos)} photos, {len(located)} with GPS -> {out / 'photos.json'}")
    if no_gps:
        print(f"{len(no_gps)} have no GPS (shown in the gallery, not on the map):")
        for n in no_gps[:20]:
            print("  -", n)


if __name__ == "__main__":
    main()
