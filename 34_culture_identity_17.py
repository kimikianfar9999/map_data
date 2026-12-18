"""Cultural experience and local identity indices for region 17 neighbourhoods.

Both indices are built only from data already in the project (OSM points, OSM
streets, Overture buildings, neighbourhood population), so they can be rebuilt
at any time.

Cultural experience (0..100)
  0.30 supply    cultural places per 10,000 people
  0.35 access    share of buildings within 500 m (straight line) of one
  0.20 variety   Shannon evenness over cultural place types
  0.15 third places (cafe, restaurant, juice bar ...) per 10,000 people

Local identity (0..100)
  0.35 heritage  historic / tourism places per km2
  0.30 anchors   place of worship, community centre, library, market per 10,000
  0.20 naming    share of street length that has a name
  0.15 naming    share of points of interest that have a name

Rates are scored against the whole district: a value of twice the district
median gets 100 points, and the score is capped at 100.

Coverage bias
  OSM mapping is uneven. `mapping_intensity` compares points of interest and
  OSM buildings per km2 with the district median. Counts are divided by that
  factor (capped at 2.5) to give the adjusted score. The unadjusted score is
  kept next to it, and `bias` in the stats file shows the correlation between
  the unadjusted cultural score and mapping intensity.

Outputs:
- out/region17_culture_identity.csv
- out/culture_identity_stats.json
"""
import csv
import json
import math
from collections import Counter, defaultdict

from shapely import wkt
from shapely.affinity import scale
from shapely.geometry import Point, shape
from shapely.strtree import STRtree

POLY = wkt.loads(open("data/boundary_17.wkt").read())
AREAS = json.load(open("data/areas_17.geojson"))
POIS = list(csv.DictReader(open("out/region17_pois.csv", encoding="utf-8-sig")))
POP = {r["neighbourhood"]: int(r["population"])
       for r in csv.DictReader(open("out/region17_population.csv", encoding="utf-8-sig"))}
NAMED = {r["neighbourhood"]: float(r["named_pct"])
         for r in csv.DictReader(open("out/region17_passage_quality.csv", encoding="utf-8-sig"))}

LAT0 = POLY.centroid.y
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110574


def metres(pt, lon, lat):
    return math.hypot((pt.x - lon) * MX, (pt.y - lat) * MY)


nb = {}
for f in AREAS["features"]:
    p = f["properties"]
    if str(p.get("level")) != "11":
        continue
    g = shape(f["geometry"])
    g = g if g.is_valid else g.buffer(0)
    nb[p["name"]] = {
        "poly": g,
        "km2": scale(g, xfact=MX, yfact=MY, origin=(0, 0)).area / 1e6,
        "centroid": g.centroid,
    }
NAMES = list(nb)


def nb_of(lon, lat):
    pt = Point(lon, lat)
    for n, d in nb.items():
        if d["poly"].contains(pt):
            return n
    return ""


CULTURE = {"cinema", "theatre", "arts_centre", "library", "museum", "gallery",
           "community_centre", "events_venue", "artwork", "monument", "memorial",
           "public_bookcase"}
# OSM tags cultural facilities inconsistently: a "سرای محله" can be tagged as a
# university, a government office or a neighbourhood; a "خانه فرهنگ" as artwork.
# Recover the real type from the name.
NAME_TYPES = [("کتابخانه", "library"), ("فرهنگسرا", "culture_centre"),
              ("خانه فرهنگ", "culture_centre"), ("سرای محله", "community_centre"),
              ("کانون", "community_centre"), ("نگارخانه", "gallery"),
              ("موزه", "museum"), ("سینما", "cinema"), ("تئاتر", "theatre"),
              ("تماشاخانه", "theatre"), ("خانه هنرمندان", "arts_centre")]
THIRD = {"cafe", "restaurant", "juice_bar", "ice_cream", "food_court", "bar", "pub"}
ANCHOR = {"place_of_worship", "community_centre", "library", "marketplace"}
HERITAGE_TOURISM = {"museum", "attraction", "artwork", "gallery", "monument", "memorial",
                    "viewpoint", "archaeological_site", "zoo", "theme_park"}


def tags(r):
    t = {}
    for part in (r.get("other_tags") or "").split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            t[k.strip()] = v.strip()
    return t


def culture_type(r):
    if r["category_raw"] in ("platform", "rail", "bus_stop", "halt", "station"):
        return None
    if r["category_raw"] in CULTURE:
        return r["category_raw"]
    name = r.get("name") or ""
    for kw, t in NAME_TYPES:
        if kw in name:
            return t
    return None


def is_heritage(r):
    t = tags(r)
    if r["category_raw"] in HERITAGE_TOURISM:
        return True
    return bool(t.get("historic") or t.get("heritage") or
                (t.get("tourism") in ("museum", "attraction", "artwork", "gallery",
                                      "monument", "memorial", "viewpoint")))


poi_nb = defaultdict(list)
for r in POIS:
    n = r.get("neighbourhood") or nb_of(float(r["lon"]), float(r["lat"]))
    if n in nb:
        poi_nb[n].append(r)

# ---- buildings (Overture, complete set) and 500 m access to a cultural place
bld = []
for f in json.load(open("out/region17_building_population_overture.geojson"))["features"]:
    g = f.get("geometry") or {}
    if g.get("type") != "Polygon" and g.get("type") != "MultiPolygon":
        continue
    try:
        s = shape(g)
    except Exception:
        continue
    c = s.centroid
    if c.is_empty:
        continue
    n = nb_of(c.x, c.y)
    if n:
        bld.append((c.x, c.y, n))
bld_pts = [Point(x, y) for x, y, _ in bld]
culture_pts = [(float(r["lon"]), float(r["lat"]), r["neighbourhood"], culture_type(r))
               for r in POIS if culture_type(r) and r["neighbourhood"] in nb]
tree = STRtree([Point(x, y) for x, y, *_ in culture_pts])

near_total = Counter()
near_near = Counter()
near_dist = defaultdict(list)
for (x, y, n), p in zip(bld, bld_pts):
    near_total[n] += 1
    if not culture_pts:
        near_dist[n].append(3000.0)
        continue
    i = tree.nearest(p)
    d = metres(p, culture_pts[i][0], culture_pts[i][1])
    near_dist[n].append(d)
    if d <= 500:
        near_near[n] += 1

# ---- coverage bias: points of interest and OSM buildings per km2
osm_bld = Counter()
for line in open("data/raw_buildings.jsonl"):
    t = json.loads(line)
    c = t.get("__coords") or []
    if not c:
        continue
    cx = sum(p[0] for p in c) / len(c)
    cy = sum(p[1] for p in c) / len(c)
    n = nb_of(cx, cy)
    if n:
        osm_bld[n] += 1


def median(v):
    s = sorted(v)
    if not s:
        return 0
    m = len(s) // 2
    return s[m] if len(s) % 2 else (s[m - 1] + s[m]) / 2


poi_km2 = {n: len(poi_nb[n]) / nb[n]["km2"] for n in NAMES}
bld_km2 = {n: osm_bld[n] / nb[n]["km2"] for n in NAMES}
mp, mb = median(list(poi_km2.values())), median(list(bld_km2.values()))
coverage = {n: 0.5 * (poi_km2[n] / mp if mp else 0) + 0.5 * (bld_km2[n] / mb if mb else 0)
            for n in NAMES}

# ---- counts per neighbourhood
rows = []
cat_all = set()
for n in NAMES:
    c = Counter(culture_type(r) for r in poi_nb[n] if culture_type(r))
    cat_all |= set(c)
    rows.append({
        "neighbourhood": n,
        "area_km2": round(nb[n]["km2"], 2),
        "population": POP.get(n, 0),
        "pois": len(poi_nb[n]),
        "culture": sum(c.values()),
        "culture_types": len(c),
        "third": sum(1 for r in poi_nb[n] if r["category_raw"] in THIRD),
        "heritage": sum(1 for r in poi_nb[n] if is_heritage(r)),
        "anchors": sum(1 for r in poi_nb[n]
                       if r["category_raw"] in ANCHOR or "مسجد" in (r.get("name") or "")
                       or "سرای محله" in (r.get("name") or "")),
        "named_pois": sum(1 for r in poi_nb[n] if r.get("name")),
        "buildings": near_total[n],
        "buildings_500m": near_near[n],
        "named_street_pct": NAMED.get(n, 0),
        "mapping_intensity": round(coverage[n], 2),
        "_cats": c,
    })
K = max(1, len(cat_all))


def rate(v, per, pop):
    return (v / pop * per) if pop else 0


def target(vals):
    m = median(vals)
    return m * 2 if m else 1


tgt_culture = target([rate(r["culture"], 10000, r["population"]) for r in rows])
tgt_third = target([rate(r["third"], 10000, r["population"]) for r in rows])
tgt_heritage = target([r["heritage"] / r["area_km2"] for r in rows])
tgt_anchor = target([rate(r["anchors"], 10000, r["population"]) for r in rows])


def cap(v):
    return max(0.0, min(100.0, 100.0 * v))


for r in rows:
    c = r["_cats"]
    tot = sum(c.values())
    H = -sum((v / tot) * math.log(v / tot) for v in c.values() if v) if tot else 0
    even = min(1.0, H / math.log(K)) if tot else 0.0
    even = max(0.0, even)
    r["culture_per_10k"] = round(rate(r["culture"], 10000, r["population"]), 2)
    r["third_per_10k"] = round(rate(r["third"], 10000, r["population"]), 2)
    r["heritage_per_km2"] = round(r["heritage"] / r["area_km2"], 2)
    r["anchors_per_10k"] = round(rate(r["anchors"], 10000, r["population"]), 2)
    r["access_500m_pct"] = round(100 * r["buildings_500m"] / r["buildings"], 1) if r["buildings"] else 0
    r["median_distance_m"] = round(median(near_dist[r["neighbourhood"]]), 0)
    r["access_score"] = round(max(0.0, 1 - min(r["median_distance_m"], 1500) / 1500), 2)
    r["culture_variety"] = round(even, 2)
    r["named_poi_pct"] = round(100 * r["named_pois"] / r["pois"], 1) if r["pois"] else 0
    f = min(2.0, max(0.5, r["mapping_intensity"]))
    r["coverage_adjust"] = round(f, 2)
    r["culture_raw"] = round(cap(
        0.30 * r["culture_per_10k"] / tgt_culture
        + 0.35 * r["access_score"]
        + 0.20 * even
        + 0.15 * r["third_per_10k"] / tgt_third), 1)
    r["culture_adj"] = round(cap(
        0.30 * r["culture_per_10k"] / f / tgt_culture
        + 0.35 * r["access_score"]
        + 0.20 * even
        + 0.15 * r["third_per_10k"] / f / tgt_third), 1)
    r["identity_raw"] = round(cap(
        0.35 * r["heritage_per_km2"] / tgt_heritage
        + 0.30 * r["anchors_per_10k"] / tgt_anchor
        + 0.20 * r["named_street_pct"] / 100
        + 0.15 * r["named_poi_pct"] / 100), 1)
    r["identity_adj"] = round(cap(
        0.35 * r["heritage_per_km2"] / f / tgt_heritage
        + 0.30 * r["anchors_per_10k"] / f / tgt_anchor
        + 0.20 * r["named_street_pct"] / 100
        + 0.15 * r["named_poi_pct"] / 100), 1)


def pearson(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if not sx or not sy:
        return 0
    return round(sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy), 2)


bias_culture = pearson([r["culture_raw"] for r in rows], [r["mapping_intensity"] for r in rows])
bias_identity = pearson([r["identity_raw"] for r in rows], [r["mapping_intensity"] for r in rows])

rows.sort(key=lambda r: (-r["culture_adj"], r["neighbourhood"]))
for i, r in enumerate(rows, 1):
    r["culture_rank"] = i
rows.sort(key=lambda r: (-r["identity_adj"], r["neighbourhood"]))
for i, r in enumerate(rows, 1):
    r["identity_rank"] = i
rows.sort(key=lambda r: (r["culture_rank"], r["neighbourhood"]))

cols = ["neighbourhood", "area_km2", "population", "pois", "culture", "culture_per_10k",
        "culture_types", "culture_variety", "access_500m_pct", "median_distance_m",
        "access_score", "third", "third_per_10k",
        "heritage", "heritage_per_km2", "anchors", "anchors_per_10k",
        "named_street_pct", "named_poi_pct", "buildings", "buildings_500m",
        "mapping_intensity", "coverage_adjust",
        "culture_raw", "culture_adj", "culture_rank", "identity_raw", "identity_adj", "identity_rank"]
with open("out/region17_culture_identity.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    for r in rows:
        w.writerow(r)


def summ(key):
    s = sorted(rows, key=lambda r: -r[key])
    return {"best": [{"neighbourhood": r["neighbourhood"], "score": r[key]} for r in s[:3]],
            "worst": [{"neighbourhood": r["neighbourhood"], "score": r[key]} for r in s[-3:]]}


stats = {
    "weights": {
        "culture": {"supply": 0.30, "access_500m": 0.35, "variety": 0.20, "third_places": 0.15},
        "identity": {"heritage": 0.35, "anchors": 0.30, "named_streets": 0.20,
                     "named_pois": 0.15},
    },
    "targets": {"culture_per_10k": round(tgt_culture, 2), "third_per_10k": round(tgt_third, 2),
                "heritage_per_km2": round(tgt_heritage, 2), "anchors_per_10k": round(tgt_anchor, 2)},
    "district": {
        "pois": len(POIS), "culture": sum(r["culture"] for r in rows),
        "heritage": sum(r["heritage"] for r in rows),
        "anchors": sum(r["anchors"] for r in rows),
        "third": sum(r["third"] for r in rows),
        "culture_types": len(cat_all),
        "buildings_within_500m_pct": round(100 * sum(r["buildings_500m"] for r in rows)
                                           / max(1, sum(r["buildings"] for r in rows)), 1),
        "median_distance_m": round(median([r["median_distance_m"] for r in rows]), 0),
    },
    "neighbourhoods": [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows],
    "culture": summ("culture_adj"),
    "identity": summ("identity_adj"),
    "bias": {"culture_vs_mapping": bias_culture, "identity_vs_mapping": bias_identity,
             "note": "همبستگی بین نمرهٔ خام و شدت نقشه‌نگاری. مقدار بالا یعنی نمره تحت تأثیر "
                     "میزان ثبت داده در OSM است، نه فقط وضعیت واقعی محله."},
    "note": "فقط ۲۳ مکان فرهنگی در کل منطقه ثبت شده است؛ رتبهٔ محله‌هایی که ۰ تا ۱ مکان دارند "
            "ناپایدار است. این دو شاخص از داده‌های عمومی ساخته شده‌اند و جانشین سنجش مستقیم نیستند. "
            "دسترسی با فاصلهٔ خط مستقیم ۵۰۰ متر سنجیده شده، نه مسیر پیاده. "
            "سهم نشانه‌های تاریخی به ثبت آن‌ها در OSM وابسته است.",
}
json.dump(stats, open("out/culture_identity_stats.json", "w"), ensure_ascii=False, indent=1)

print(f"culture POIs {stats['district']['culture']} | heritage {stats['district']['heritage']} "
      f"| anchors {stats['district']['anchors']} | third places {stats['district']['third']}")
print(f"buildings within 500 m of a cultural place: {stats['district']['buildings_within_500m_pct']}%")
print(f"bias: culture {bias_culture} | identity {bias_identity}")
print("\nCulture (adjusted):")
for r in rows:
    print(f"  {r['culture_rank']:>2}. {r['neighbourhood']}: {r['culture_adj']} "
          f"(raw {r['culture_raw']}, cover x{r['coverage_adjust']})")
print("\nIdentity (adjusted):")
for r in sorted(rows, key=lambda r: r["identity_rank"]):
    print(f"  {r['identity_rank']:>2}. {r['neighbourhood']}: {r['identity_adj']} "
          f"(raw {r['identity_raw']})")
