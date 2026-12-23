"""Bring data/ up to date: satellite pictures, cloud movement and satellite orbits.

Only what is new is downloaded, so this can run every ten minutes. Shared by the Windows and Mac programs.
With --locate it instead sets the place from the public IP address; the programs ask the user first.
"""
import io, json, math, os, ssl, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import cv2
import numpy as np
from PIL import Image

SAT_LON, K = 140.7, 20466275 / 65536 * 180 / math.pi / 5500
TILE = 688
SLIDER = "https://slider.cira.colostate.edu/data"
DATA = Path(__file__).parent / "data"
DATA.mkdir(exist_ok=True)
PLACE = DATA / "place.json"
HOME = json.loads(PLACE.read_text(encoding="utf-8")) if PLACE.exists() else {"name": "TOKYO", "lat": 35.68, "lon": 139.69}
TLS = None
if sys.platform == "darwin":  # Python from python.org does not use the certificates of macOS
    import certifi
    TLS = ssl.create_default_context(cafile=certifi.where())


def get(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "nadir-wallpaper"})
            return urllib.request.urlopen(req, timeout=20, context=TLS).read()
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(1 + i)


def js(url):
    return json.loads(get(url))


def project(lat, lon):
    """Latitude/longitude to fractional position on the satellite's full disk."""
    a, b, h = 6378.137, 6356.7523, 42164.0
    la = math.atan((b / a) ** 2 * math.tan(math.radians(lat)))
    dl = math.radians(lon - SAT_LON)
    r = b / math.sqrt(1 - (1 - (b / a) ** 2) * math.cos(la) ** 2)
    x, y, z = h - r * math.cos(la) * math.cos(dl), r * math.cos(la) * math.sin(dl), r * math.sin(la)
    return .5 + math.atan(y / x) * K, .5 - math.asin(z / math.sqrt(x * x + y * y + z * z)) * K


def mosaic(stamp, zoom, w, h, product="geocolor"):
    """Stitch the w x h pixels around the chosen place; returns the image and its rectangle on the full disk."""
    n, (u, v) = 2 ** zoom, project(HOME["lat"], HOME["lon"])
    x0, y0 = round(u * n * TILE - w / 2), round(v * n * TILE - h / 2)
    out = Image.new("RGB", (w, h))
    for r in range(max(0, y0 // TILE), min(n, (y0 + h - 1) // TILE + 1)):
        for c in range(max(0, x0 // TILE), min(n, (x0 + w - 1) // TILE + 1)):
            raw = get(f"{SLIDER}/imagery/{stamp[:4]}/{stamp[4:6]}/{stamp[6:8]}/himawari---full_disk/"
                      f"{product}/{stamp}/{zoom:02d}/{r:03d}_{c:03d}.png")
            out.paste(Image.open(io.BytesIO(raw)).convert("RGB"), (c * TILE - x0, r * TILE - y0))
    return out, [x0 / n / TILE, y0 / n / TILE, w / n / TILE, h / n / TILE]


def save(path, write):
    """Write beside the target and swap it in, so the page never reads half a file."""
    part = path.with_name(path.name + ".part")
    write(part)
    os.replace(part, path)


def picture(t, zoom):
    """The file name of the picture taken at t, downloading it unless it is already here."""
    f, meta = DATA / f"{t}-{zoom}.jpg", DATA / f"{t}-{zoom}.json"
    if not (f.exists() and meta.exists()):
        big = DATA / f"{t}-4.jpg"
        if zoom == 3 and big.exists() and big.with_suffix(".json").exists():  # was the newest picture until now
            im, rect = Image.open(big).resize((2304, 1296), Image.LANCZOS), json.loads(big.with_suffix(".json").read_text())
        else:
            im, rect = mosaic(t, zoom, *((4608, 2592) if zoom == 4 else (2304, 1296)))
        save(meta, lambda p: p.write_text(json.dumps(rect)))
        save(f, lambda p: im.save(p, "JPEG", quality=88))
    return {"t": t, "img": f.name, "rect": json.loads(meta.read_text())}


def index_table():
    """The infrared pictures arrive coloured. This maps their colours back to one scale, 0 warm to 255 cold."""
    path = [(0, (0, 0, 0)), (.6, (192, 192, 192)), (.601, (0, 255, 255)), (.75, (0, 0, 110)), (.85, (0, 255, 0)),
            (.9, (255, 255, 0)), (.95, (255, 0, 0)), (1, (0, 0, 0))]
    at = np.linspace(0, .999, 1000)
    rgb = np.stack([np.interp(at, [p for p, _ in path], [c[i] for _, c in path]) for i in range(3)], 1)
    keep = ~((at > .6) & (at < .601)) & (at < .985)  # its black end cannot be told from warm black
    at, rgb = at[keep], rgb[keep]
    q = np.stack(np.meshgrid(*[np.arange(32) * 8 + 4] * 3, indexing="ij"), -1).reshape(-1, 3)
    return np.concatenate([(at[((part[:, None] - rgb) ** 2).sum(2).argmin(1)] * 255) for part in np.array_split(q, 64)]).astype(np.uint8)


def infrared(t):
    """Band 13 (10.3 um) at the same moment and place, as one brightness: the colder, the brighter."""
    f = DATA / f"{t}-ir.jpg"
    if not f.exists():
        im = np.asarray(mosaic(t, 3, 2304, 1296, "band_13")[0]).astype(np.uint32) // 8
        cold = index_table()[im[..., 0] * 1024 + im[..., 1] * 32 + im[..., 2]]
        save(f, lambda p: Image.fromarray(cold).save(p, "JPEG", quality=90))
    return f.name


def clouds(times):
    """14 hours at half-hour steps, plus the newest picture at full 4K detail.

    Pictures are slightly wider than the screen shows, so the camera has something real to pan into.
    """
    def frame(t):
        try:
            return picture(t, 4 if t == times[0] else 3)
        except Exception as e:
            print("frame skipped", t, e, file=sys.stderr)

    with ThreadPoolExecutor(8) as pool:
        wanted = [t for t in times[1:85] if t[10:12] in ("00", "30")] + [times[0]]
        return sorted((f for f in pool.map(frame, wanted) if f), key=lambda f: f["t"])


FLOW_RANGE = .04  # largest movement between two frames, as a fraction of picture size


def motion(a, b):
    """Cloud movement from picture a to picture b, as pixel offsets on a 960 x 540 grid, and its uncertainty."""
    def gray(im):
        return cv2.createCLAHE(3, (8, 8)).apply(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY))

    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    a, b = gray(a), gray(b)
    ahead, back = dis.calc(a, b, None), dis.calc(b, a, None)
    y, x = np.mgrid[0:540, 0:960].astype(np.float32)
    gap = np.linalg.norm(ahead + cv2.remap(back, x + ahead[..., 0], y + ahead[..., 1], cv2.INTER_LINEAR), axis=2)
    # Trust movement that agrees in both directions; fill the rest from its surroundings.
    w = np.exp(-(gap / 3) ** 2) + 1e-3
    return cv2.GaussianBlur(ahead * w[..., None], (0, 0), 4) / cv2.GaussianBlur(w, (0, 0), 4)[..., None], cv2.GaussianBlur(gap, (0, 0), 2)


def decode(f):
    raw = np.fromfile(DATA / f["img"], np.uint8)
    return cv2.resize(cv2.imdecode(raw, cv2.IMREAD_COLOR), (960, 540), interpolation=cv2.INTER_AREA)


def add_motion(frames):
    """Attach the movement to each frame, and follow individual clouds through all of them."""
    def move(k):
        a, b = frames[k], frames[k + 1]
        kept, png = DATA / f"{a['t']}-{b['t']}.npy", DATA / f"{a['t']}-{b['t']}.png"
        if not (kept.exists() and png.exists()):
            v, gap = motion(ims[k], ims[k + 1])
            small = cv2.resize(v, (320, 180), interpolation=cv2.INTER_AREA) / (960, 540) / FLOW_RANGE
            rg = np.clip(small * 127 + 128, 0, 255).round().astype(np.uint8)
            code = cv2.imencode(".png", np.dstack([np.zeros((180, 320), np.uint8), rg[..., 1], rg[..., 0]]))[1]
            save(png, lambda p: p.write_bytes(code.tobytes()))

            def write(p):
                with open(p, "wb") as f:
                    np.save(f, cv2.resize(np.dstack([v, gap]), (480, 270), interpolation=cv2.INTER_AREA).astype(np.float16))  # smooth enough for half size
            save(kept, write)
        a["flow"] = png.name
        m = np.load(kept).astype(np.float32)
        return m[..., :2], m[..., 2]

    with ThreadPoolExecutor(4) as pool:
        ims = list(pool.map(decode, frames))
        moves = list(pool.map(move, range(len(frames) - 1)))
    when = [datetime.strptime(f["t"], "%Y%m%d%H%M%S") for f in frames]
    return track(ims, moves, [(b - a).total_seconds() / 3600 for a, b in zip(when, when[1:])])


def track(ims, moves, hours, count=46, spacing=62):
    """Pick distinct cloud features and carry each along the measured movement until its cloud is gone."""
    limit = np.array([960, 540]) * FLOW_RANGE
    done, live = [], []
    for i, im in enumerate(ims):
        cloud = cv2.GaussianBlur(im.min(axis=2), (0, 0), 2)
        kept = []
        for t in live:
            x, y = t["p"][-1]
            ok = not t.get("lost") and 8 < x < 952 and 8 < y < 532 and cloud[int(y), int(x)] > 78
            ok = ok and all(math.hypot(x - o["p"][-1][0], y - o["p"][-1][1]) > spacing * .5 for o in kept)
            (kept if ok else done).append(t)
        live = kept
        if i < len(ims) - 2 and len(live) < count:
            mask = ((cloud > 95) * 255).astype(np.uint8)
            mask[:12], mask[-12:], mask[:, :12], mask[:, -12:] = 0, 0, 0, 0
            for t in live:
                cv2.circle(mask, tuple(int(v) for v in t["p"][-1]), spacing, 0, -1)
            grey = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
            found = cv2.goodFeaturesToTrack(grey, count - len(live), .02, spacing, mask=mask, blockSize=9)
            live += [{"i": i, "p": [tuple(map(float, q[0]))]} for q in (found if found is not None else [])]
        if i < len(moves):
            for t in live:
                x, y = t["p"][-1]
                step, doubt = moves[i][0][int(y) // 2, int(x) // 2], moves[i][1][int(y) // 2, int(x) // 2]
                # A lost cloud ends its track: uncertain match, or faster than about 280 km/h (one pixel is some 5 km).
                if doubt > 1.5 or math.hypot(*step) * 5 / hours[i] > 280:
                    t["lost"] = True
                    continue
                dx, dy = np.clip(step, -limit, limit)
                t["p"].append((float(np.clip(x + dx, 0, 959)), float(np.clip(y + dy, 0, 539))))
    return [{"i": t["i"], "p": [round(v / n, 5) for q in t["p"] for v, n in zip(q, (960, 540))]}
            for t in done + live if len(t["p"]) >= 4]


def satellites():
    sats, seen = [], set()
    for g in ("stations", "weather", "resource"):
        about = {s["NORAD_CAT_ID"]: s for s in js(f"https://celestrak.org/satcat/records.php?GROUP={g}&FORMAT=json")}
        for s in js(f"https://celestrak.org/NORAD/elements/gp.php?GROUP={g}&FORMAT=json"):
            if s["NORAD_CAT_ID"] in seen:
                continue
            seen.add(s["NORAD_CAT_ID"])
            known = about.get(s["NORAD_CAT_ID"], {})
            sats.append({"id": s["NORAD_CAT_ID"], "name": s["OBJECT_NAME"], "owner": known.get("OWNER", "?"),
                         "site": known.get("LAUNCH_SITE"), "launched": known.get("LAUNCH_DATE"),
                         "group": g, "epoch": s["EPOCH"] + "Z", "n": s["MEAN_MOTION"], "e": s["ECCENTRICITY"],
                         "i": s["INCLINATION"], "raan": s["RA_OF_ASC_NODE"], "argp": s["ARG_OF_PERICENTER"],
                         "m": s["MEAN_ANOMALY"]})
    return sats


def orbits():
    """Satellite orbits, refreshed twice a day; an old copy is better than none."""
    f = DATA / "sats.json"
    if not f.exists() or time.time() - f.stat().st_mtime > 12 * 3600:
        try:
            found = satellites()
            save(f, lambda p: p.write_text(json.dumps(found), encoding="utf-8"))
        except Exception as e:
            print("orbits not refreshed", e, file=sys.stderr)
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []


def locate():
    """Set the place from the public IP address. Prints what happened: set, outside or failed."""
    try:
        r = js("https://ipwho.is/?fields=success,city,latitude,longitude")
        city, lat, lon = r["city"], float(r["latitude"]), float(r["longitude"])
        if not city:
            raise ValueError("no city")
    except Exception as e:
        print("place not found:", e, file=sys.stderr)
        return "failed"
    # Within 60 degrees of the point on the equator below the satellite.
    if math.cos(math.radians(lat)) * math.cos(math.radians(lon - SAT_LON)) < .5:
        return "outside"
    place = {"name": city.upper(), "lat": round(lat, 2), "lon": round(lon, 2)}
    save(PLACE, lambda p: p.write_text(json.dumps(place, ensure_ascii=False), encoding="utf-8"))
    return "set"


def main():
    if not PLACE.exists():
        save(PLACE, lambda p: p.write_text(json.dumps(HOME), encoding="utf-8"))
    began, index = time.time(), DATA / "data.json"
    old = json.loads(index.read_text(encoding="utf-8")) if index.exists() else {}
    times = [str(t) for t in js(f"{SLIDER}/json/himawari/full_disk/geocolor/latest_times.json")["timestamps_int"]]
    if old.get("place") == HOME and old["frames"][-1]["t"] == times[0] and "heat" in old["frames"][-1]:
        return print("already up to date", times[0])
    if old.get("place") != HOME:  # pictures are cut around the place, so none can be kept
        for f in DATA.glob("2*"):
            f.unlink()
        old = {}
    frames = clouds(times)
    if len(frames) < 2:
        sys.exit("not enough pictures")
    try:
        frames[-1]["heat"] = infrared(frames[-1]["t"])
    except Exception as e:  # published a little later than the colour picture at times; tried again next run
        print("infrared skipped", e, file=sys.stderr)
    data = {"frames": frames, "tracks": add_motion(frames), "sats": orbits(), "flowRange": FLOW_RANGE, "place": HOME,
            "captured": datetime.now(timezone.utc).isoformat()}
    save(index, lambda p: p.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8"))
    # Drop pictures that neither this version nor the one a page may still be showing refers to.
    use = {Path(f[k]).stem for d in (old, data) for f in d.get("frames", []) for k in ("img", "flow", "heat") if k in f}
    for f in DATA.glob("2*"):
        if f.name.split(".")[0] not in use:
            f.unlink(missing_ok=True)
    print(len(frames), "pictures", len(data["tracks"]), "tracks up to", frames[-1]["t"], f"in {time.time() - began:.0f}s")


if __name__ == "__main__":
    print(locate()) if "--locate" in sys.argv else main()
