"""Proxy for social trust in region 17 neighbourhoods.

This is a PROXY, not a measurement of social trust. Trust is a survey
construct: it comes from asking people whether neighbours help, whether
local institutions can be relied on, and whether people take part in
community life. The project has no such survey data. This index uses only
what is already in the project: the density of local institutions and of
third places (places where people meet without an appointment).

Local institutions (نهادهای محلی)
  place of worship, library, school, clinic, doctor, pharmacy, hospital,
  police, fire station, post office, town hall, marketplace, plus places
  whose name contains "سرای محله", "کانون" or "مسجد".

Third places (فضاهای شخص سوم)
  cafe, restaurant, fast food, ice cream, bakery, park, playground,
  sports pitch, sports centre.

Score (0..100)
  0.40  local institutions per 10,000 people
  0.40  third places per 10,000 people
  0.20  variety of local institution types (Shannon evenness)

Rates are scored against the district: twice the district median gets 100.
Counting is adjusted for uneven OSM mapping with `mapping_intensity`
(0.5..2.0), the same correction as in 34_culture_identity_17.py.

Why the index is weak
  - Trust is about relations between people, not about buildings.
  - A mosque or a cafe can be empty, closed or unwelcoming. The data has no
    attendance, membership or use.
  - Some institutions are missing from OSM (many سرای محله are untagged).
  - Small counts per neighbourhood make ranks unstable.

Outputs:
- out/region17_trust_proxy.csv
- out/trust_proxy_stats.json
"""
import csv
import json
import math
from collections import Counter, defaultdict

from shapely import wkt
from shapely.affinity import scale
from shapely.geometry import Point, shape

POLY = wkt.loads(open("data/boundary_17.wkt").read())
AREAS = json.load(open("data/areas_17.geojson"))
POIS = list(csv.DictReader(open("out/region17_pois.csv", encoding="utf-8-sig")))
POP = {r["neighbourhood"]: int(r["population"])
       for r in csv.DictReader(open("out/region17_population.csv", encoding="utf-8-sig"))}

LAT0 = POLY.centroid.y
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110574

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


INSTITUTION = {"place_of_worship", "mosque", "library", "school", "clinic", "doctors",
               "pharmacy", "hospital", "police", "fire_station", "post_office",
               "townhall", "marketplace"}
INSTITUTION_NAME = ("سرای محله", "کانون", "مسجد", "حسینیه")
THIRD = {"cafe", "restaurant", "fast_food", "ice_cream", "bakery",
         "park", "playground", "pitch", "sports_centre"}


def institution_type(r):
    cat = r["category_raw"]
    if cat in INSTITUTION:
        return cat
    name = r.get("name") or ""
    for kw in INSTITUTION_NAME:
        if kw in name:
            return "community_centre"
    return None


def third_type(r):
    return r["category_raw"] if r["category_raw"] in THIRD else None


poi_nb = defaultdict(list)
for r in POIS:
    n = r.get("neighbourhood") or nb_of(float(r["lon"]), float(r["lat"]))
    if n in nb:
        poi_nb[n].append(r)

# uneven OSM mapping, same method as the culture/identity script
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
cat_all = set()
for n in NAMES:
    inst = Counter(institution_type(r) for r in poi_nb[n] if institution_type(r))
    third = Counter(third_type(r) for r in poi_nb[n] if third_type(r))
    cat_all |= set(inst)
    rows.append({
        "neighbourhood": n,
        "area_km2": round(nb[n]["km2"], 2),
        "population": POP.get(n, 0),
        "pois": len(poi_nb[n]),
        "institutions": sum(inst.values()),
        "institution_types": len(inst),
        "third_places": sum(third.values()),
        "mapping_intensity": round(coverage[n], 2),
        "_inst": inst,
        "_third": third,
    })
K = max(1, len(cat_all))


def rate(v, per, pop):
    return (v / pop * per) if pop else 0


def target(vals):
    m = median(vals)
    return m * 2 if m else 1


tgt_inst = target([rate(r["institutions"], 10000, r["population"]) for r in rows])
tgt_third = target([rate(r["third_places"], 10000, r["population"]) for r in rows])


def cap(v):
    return max(0.0, min(100.0, 100.0 * v))


for r in rows:
    c = r["_inst"]
    tot = sum(c.values())
    H = -sum((v / tot) * math.log(v / tot) for v in c.values() if v) if tot else 0
    even = max(0.0, min(1.0, H / math.log(K))) if tot else 0.0
    r["inst_per_10k"] = round(rate(r["institutions"], 10000, r["population"]), 2)
    r["third_per_10k"] = round(rate(r["third_places"], 10000, r["population"]), 2)
    r["institution_variety"] = round(even, 2)
    f = min(2.0, max(0.5, r["mapping_intensity"]))
    r["coverage_adjust"] = round(f, 2)
    r["trust_raw"] = round(cap(
        0.40 * r["inst_per_10k"] / tgt_inst
        + 0.40 * r["third_per_10k"] / tgt_third
        + 0.20 * even), 1)
    r["trust_adj"] = round(cap(
        0.40 * r["inst_per_10k"] / f / tgt_inst
        + 0.40 * r["third_per_10k"] / f / tgt_third
        + 0.20 * even), 1)
    # count stability only: how many places were observed. It says nothing about
    # how well the index measures trust.
    observed = r["institutions"] + r["third_places"]
    r["count_stability"] = "high" if observed >= 15 else ("medium" if observed >= 7 else "low")


def pearson(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if not sx or not sy:
        return 0
    return round(sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy), 2)


bias = pearson([r["trust_raw"] for r in rows], [r["mapping_intensity"] for r in rows])

rows.sort(key=lambda r: (-r["trust_adj"], r["neighbourhood"]))
for i, r in enumerate(rows, 1):
    r["trust_rank"] = i

cols = ["neighbourhood", "area_km2", "population", "pois", "institutions",
        "inst_per_10k", "institution_types", "institution_variety",
        "third_places", "third_per_10k", "mapping_intensity", "coverage_adjust",
        "trust_raw", "trust_adj", "trust_rank", "count_stability"]
with open("out/region17_trust_proxy.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    for r in rows:
        w.writerow(r)

inst_all = Counter()
third_all = Counter()
for r in rows:
    inst_all.update(r["_inst"])
    third_all.update(r["_third"])

stats = {
    "status": "proxy",
    "warning": "این شاخص اعتماد اجتماعی را اندازه نمی‌گیرد. فقط چگالی نهادهای محلی و "
               "فضاهای شخص سوم را می‌سنجد و آن را به‌عنوان جانشین ضعیف گزارش می‌کند.",
    "weights": {"institutions_per_10k": 0.40, "third_places_per_10k": 0.40,
                "institution_variety": 0.20},
    "targets": {"inst_per_10k": round(tgt_inst, 2), "third_per_10k": round(tgt_third, 2)},
    "district": {
        "pois": len(POIS),
        "institutions": sum(r["institutions"] for r in rows),
        "third_places": sum(r["third_places"] for r in rows),
        "institution_types": len(cat_all),
        "institutions_by_type": dict(inst_all.most_common()),
        "third_places_by_type": dict(third_all.most_common()),
        "bias_vs_mapping": bias,
        "count_stability_note": "برچسب high/medium/low فقط به شمار مکان‌های مشاهده‌شده "
                                "اشاره دارد، نه به اعتبار شاخص.",
        "neighbourhoods_low_count": [r["neighbourhood"] for r in rows
                                     if r["count_stability"] == "low"],
    },
    "neighbourhoods": [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows],
    "best": [{"neighbourhood": r["neighbourhood"], "score": r["trust_adj"]} for r in rows[:3]],
    "worst": [{"neighbourhood": r["neighbourhood"], "score": r["trust_adj"]} for r in rows[-3:]],
    "missing_data": [
        "پاسخ مستقیم مردم به پرسش‌های اعتماد (به همسایه، به مردم محله، به نهادهای محلی).",
        "عضویت و مشارکت: تشکل‌های محلی، خیریه‌ها، شورایاری، داوطلبی.",
        "رفت‌وآمد و استفاده: شمار مراجعه به مسجد، سرای محله، کتابخانه و کافه.",
        "احساس امنیت و آمار جرم در سطح محله.",
        "مدت سکونت و جابه‌جایی جمعیت (ترکیب اجتماعی محله).",
        "شبکهٔ روابط: با چه کسی در محله در تماس هستید.",
    ],
    "weaknesses": [
        "اعتماد رابطهٔ بین مردم است، نه ساختمان؛ چگالی مکان فقط شرط امکان است.",
        "مکان ثبت‌شده می‌تواند تعطیل، خالی یا ناخوشایند باشد؛ دادهٔ بهره‌برداری نداریم.",
        "بسیاری از سرای محله‌ها در OSM ثبت نشده‌اند و برچسب درستی هم ندارند.",
        "شمار مشاهده‌ها در چند محله کم است و رتبه ناپایدار می‌شود.",
    ],
    "note": "برای ارتقا به سنجش واقعی، یک پیمایش کوتاه محله‌ای لازم است: ۵ تا ۸ پرسش "
            "اعتماد و مشارکت، با نمونهٔ حداقل ۱۰۰ نفر در هر محله.",
}
json.dump(stats, open("out/trust_proxy_stats.json", "w"), ensure_ascii=False, indent=1)

print(f"institutions {stats['district']['institutions']} | third places "
      f"{stats['district']['third_places']} | bias {bias}")
print("institution types:", dict(inst_all.most_common()))
print("third place types:", dict(third_all.most_common()))
print("\nTrust proxy (adjusted):")
for r in rows:
    print(f"  {r['trust_rank']:>2}. {r['neighbourhood']}: {r['trust_adj']} "
          f"(raw {r['trust_raw']}, cover x{r['coverage_adjust']}, {r['count_stability']})")
