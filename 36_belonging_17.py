"""Sense-of-belonging index for region 17 neighbourhoods.

Belonging (حس تعلق) is a feeling: people belong to a place when they live
there a long time, know their neighbours, use local places every day, and
feel the place is legible and theirs. The project has no survey data, so this
index is a proxy built only from data already in the project.

Score (0..100)
  0.30  meeting anchors per 10,000 people
        place of worship, school, community centre (سرای محله / کانون),
        library, park, marketplace
  0.25  everyday needs on foot
        share of buildings within 150 m (straight line) of a grocery,
        convenience store, supermarket, butcher, bakery, pharmacy, school,
        park or playground. At 400 m the share is 100% in every neighbourhood,
        so the tighter radius is used to separate them.
  0.25  informal meeting places per 10,000 people
        cafe, restaurant, fast food, playground, sports pitch
  0.20  local legibility
        share of street length that has a name

Rates are scored against the district: twice the district median gets 100.
Counts are divided by `mapping_intensity` (0.5..2.0) to reduce the effect of
uneven OSM coverage, the same correction as in 34_culture_identity_17.py.
The unadjusted score is kept next to the adjusted one.

Outputs:
- out/region17_belonging.csv
- out/belonging_stats.json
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
PASSAGE = {r["neighbourhood"]: r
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
    }
NAMES = list(nb)


def nb_of(lon, lat):
    pt = Point(lon, lat)
    for n, d in nb.items():
        if d["poly"].contains(pt):
            return n
    return ""


ANCHOR = {"place_of_worship", "mosque", "library", "school", "marketplace",
          "park"}
ANCHOR_NAME = ("سرای محله", "کانون", "مسجد", "حسینیه")
DAILY = {"greengrocer", "convenience", "supermarket", "butcher", "bakery",
         "pharmacy", "school", "park", "playground"}
INFORMAL = {"cafe", "restaurant", "fast_food", "playground", "pitch"}


def anchor_type(r):
    cat = r["category_raw"]
    if cat in ANCHOR:
        return cat
    name = r.get("name") or ""
    for kw in ANCHOR_NAME:
        if kw in name:
            return "community_centre"
    return None


poi_nb = defaultdict(list)
for r in POIS:
    n = r.get("neighbourhood") or nb_of(float(r["lon"]), float(r["lat"]))
    if n in nb:
        poi_nb[n].append(r)

# ---- buildings and the 400 m walk to a daily need (straight line)
bld = []
for f in json.load(open("out/region17_building_population_overture.geojson"))["features"]:
    g = f.get("geometry") or {}
    if g.get("type") not in ("Polygon", "MultiPolygon"):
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
daily_pts = [(float(r["lon"]), float(r["lat"]))
             for r in POIS
             if r["category_raw"] in DAILY and r.get("neighbourhood") in nb]
tree = STRtree([Point(x, y) for x, y in daily_pts])

near_total = Counter()
near_150 = Counter()
distances = defaultdict(list)
for (x, y, n), p in zip(bld, bld_pts):
    near_total[n] += 1
    if not daily_pts:
        distances[n].append(3000.0)
        continue
    i = tree.nearest(p)
    d = metres(p, daily_pts[i][0], daily_pts[i][1])
    distances[n].append(d)
    if d <= 150:
        near_150[n] += 1

# ---- uneven OSM coverage
osm_bld = Counter()
for line in open("data/raw_buildings.jsonl"):
    t = json.loads(line)
    c = t.get("__coords") or []
    if not c:
        continue
    n = nb_of(sum(p[0] for p in c) / len(c), sum(p[1] for p in c) / len(c))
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

rows = []
for n in NAMES:
    rows.append({
        "neighbourhood": n,
        "area_km2": round(nb[n]["km2"], 2),
        "population": POP.get(n, 0),
        "pois": len(poi_nb[n]),
        "anchors": sum(1 for r in poi_nb[n] if anchor_type(r)),
        "informal": sum(1 for r in poi_nb[n] if r["category_raw"] in INFORMAL),
        "buildings": near_total[n],
        "buildings_150m": near_150[n],
        "named_street_pct": float(PASSAGE.get(n, {}).get("named_pct") or 0),
        "quality_index": float(PASSAGE.get(n, {}).get("quality_index") or 0),
        "mapping_intensity": round(coverage[n], 2),
    })


def rate(v, per, pop):
    return (v / pop * per) if pop else 0


def target(vals):
    m = median(vals)
    return m * 2 if m else 1


tgt_anchor = target([rate(r["anchors"], 10000, r["population"]) for r in rows])
tgt_informal = target([rate(r["informal"], 10000, r["population"]) for r in rows])


def cap(v):
    return max(0.0, min(100.0, 100.0 * v))


for r in rows:
    r["anchors_per_10k"] = round(rate(r["anchors"], 10000, r["population"]), 2)
    r["informal_per_10k"] = round(rate(r["informal"], 10000, r["population"]), 2)
    r["daily_150m_pct"] = (round(100 * r["buildings_150m"] / r["buildings"], 1)
                           if r["buildings"] else 0)
    r["median_daily_distance_m"] = round(median(distances[r["neighbourhood"]]), 0)
    f = min(2.0, max(0.5, r["mapping_intensity"]))
    r["coverage_adjust"] = round(f, 2)
    r["belonging_raw"] = round(cap(
        0.30 * r["anchors_per_10k"] / tgt_anchor
        + 0.25 * r["daily_150m_pct"] / 100
        + 0.25 * r["informal_per_10k"] / tgt_informal
        + 0.20 * r["named_street_pct"] / 100), 1)
    r["belonging_adj"] = round(cap(
        0.30 * r["anchors_per_10k"] / f / tgt_anchor
        + 0.25 * r["daily_150m_pct"] / 100
        + 0.25 * r["informal_per_10k"] / f / tgt_informal
        + 0.20 * r["named_street_pct"] / 100), 1)
    # count stability only; it says nothing about how well the index measures belonging
    observed = r["anchors"] + r["informal"]
    r["count_stability"] = "high" if observed >= 15 else ("medium" if observed >= 7 else "low")


def pearson(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if not sx or not sy:
        return 0
    return round(sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy), 2)


bias = pearson([r["belonging_raw"] for r in rows], [r["mapping_intensity"] for r in rows])

rows.sort(key=lambda r: (-r["belonging_adj"], r["neighbourhood"]))
for i, r in enumerate(rows, 1):
    r["belonging_rank"] = i

cols = ["neighbourhood", "area_km2", "population", "pois", "anchors", "anchors_per_10k",
        "informal", "informal_per_10k", "buildings", "buildings_150m", "daily_150m_pct",
        "median_daily_distance_m", "named_street_pct", "quality_index",
        "mapping_intensity", "coverage_adjust", "belonging_raw", "belonging_adj",
        "belonging_rank", "count_stability"]
with open("out/region17_belonging.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    for r in rows:
        w.writerow(r)

stats = {
    "status": "proxy",
    "warning": "این شاخص حس تعلق را اندازه نمی‌گیرد. فقط امکان شکل‌گیری تعلق را از روی "
               "مکان‌ها و معابر محله تخمین می‌زند.",
    "weights": {"meeting_anchors_per_10k": 0.30, "daily_needs_150m": 0.25,
                "informal_places_per_10k": 0.25, "named_streets": 0.20},
    "targets": {"anchors_per_10k": round(tgt_anchor, 2),
                "informal_per_10k": round(tgt_informal, 2)},
    "district": {
        "pois": len(POIS),
        "anchors": sum(r["anchors"] for r in rows),
        "informal": sum(r["informal"] for r in rows),
        "buildings": sum(r["buildings"] for r in rows),
        "buildings_within_150m_pct": round(
            100 * sum(r["buildings_150m"] for r in rows)
            / max(1, sum(r["buildings"] for r in rows)), 1),
        "median_daily_distance_m": round(median([r["median_daily_distance_m"] for r in rows]), 0),
        "bias_vs_mapping": bias,
        "count_stability_note": "برچسب high/medium/low فقط به شمار مکان‌های مشاهده‌شده "
                                "اشاره دارد، نه به اعتبار شاخص.",
        "neighbourhoods_low_count": [r["neighbourhood"] for r in rows
                                     if r["count_stability"] == "low"],
    },
    "neighbourhoods": rows,
    "best": [{"neighbourhood": r["neighbourhood"], "score": r["belonging_adj"]} for r in rows[:3]],
    "worst": [{"neighbourhood": r["neighbourhood"], "score": r["belonging_adj"]} for r in rows[-3:]],
    "missing_data": [
        "مدت سکونت در محله و قصد ماندن (پرسش مستقیم).",
        "مالکیت مسکن در برابر اجاره؛ جابه‌جایی جمعیت.",
        "تماس با همسایه و شبکهٔ اقوام و دوستان در محله.",
        "عضویت و مشارکت در تشکل‌ها، مسجد، سرای محله و کار داوطلبی.",
        "رضایت از محله و احساس امنیت.",
        "خاطره و دلبستگی به مکان‌های خاص (نه فقط شمار مکان‌ها).",
    ],
    "weaknesses": [
        "تعلق احساس است؛ شمار مکان فقط شرط امکان آن است، نه خود آن.",
        "سکونت کوتاه‌مدت و اجاره‌نشینی در داده دیده نمی‌شود؛ محلهٔ پرگردش می‌تواند نمرهٔ بالا بگیرد.",
        "مدرسه و مسجد به کل شهر خدمت می‌کنند، نه فقط به محله.",
        "پارک ثبت‌شده می‌تواند خصوصی یا بسته باشد؛ دادهٔ دسترسی واقعی نداریم.",
        "سهم معابر نامدار با هویت محلی شاخص قبلی هم‌پوشانی دارد.",
        "شمار مشاهده‌ها در چند محله کم است و رتبه ناپایدار می‌شود.",
    ],
    "note": "برای سنجش واقعی، ۵ تا ۸ پرسش تعلق و سکونت در هر محله لازم است: "
            "«چند سال اینجا زندگی کرده‌اید؟»، «اگر جابه‌جا شوید چقدر دلتنگ می‌شوید؟»، "
            "«همسایه‌ها را می‌شناسید؟»، «در کارهای محله شرکت می‌کنید؟».",
}
json.dump(stats, open("out/belonging_stats.json", "w"), ensure_ascii=False, indent=1)

print(f"anchors {stats['district']['anchors']} | informal {stats['district']['informal']} "
      f"| within 150 m {stats['district']['buildings_within_150m_pct']}% "
      f"| median daily distance {stats['district']['median_daily_distance_m']} m "
      f"| bias {bias}")
print("\nBelonging (adjusted):")
for r in rows:
    print(f"  {r['belonging_rank']:>2}. {r['neighbourhood']}: {r['belonging_adj']} "
          f"(raw {r['belonging_raw']}, cover x{r['coverage_adjust']}, {r['count_stability']})")
