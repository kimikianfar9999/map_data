"""Building-level population estimate for region 17.

Neighbourhood population (data.tehran.ir, ~1395) is spread over the building
footprints that OSM has inside the neighbourhood. Only residential footprints
take part: buildings with a non-residential tag (school, retail, mosque, ...)
are skipped. Weight of a building is footprint area x floors (4.08 floors when the
level tag is missing; that is the mean number of floors the municipal population
needs at 30 m2 per person, measured on the full Overture footprint set in
28_building_coverage_gap_17.py). Each estimate is capped so one footprint cannot
take an absurd share: at most 1 person per 30 m2 of floor area, and at most 400 people.
This is an estimate, not a census: OSM has few footprints in this district, so the
script also reports how much of each neighbourhood area is covered.
Output: out/region17_building_population.geojson, out/region17_building_population.csv,
out/region17_building_population_stats.json
"""
import csv
import json
import math
from collections import defaultdict

from shapely import wkt
from shapely.affinity import scale
from shapely.geometry import shape

poly = wkt.loads(open("data/boundary_17.wkt").read())
areas_fc = json.load(open("data/areas_17.geojson"))
bld_fc = json.load(open("out/region17_buildings.geojson"))
pc_rows = list(csv.DictReader(open("out/region17_percapita.csv", encoding="utf-8-sig")))

LAT0 = poly.centroid.y
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110574
# mean floors the municipal population needs on the full built footprint
# (population x 30 m2 / built footprint = 4.08, from 28_building_coverage_gap_17.py)
DEFAULT_FLOORS = 4.08

# building tags that mean housing
RESIDENTIAL = {"apartments", "residential", "house", "dwelling", "terrace", "detached",
               "semidetached_house", "bungalow", "dormitory", "block", "flats"}
# tags that say nothing about use
UNKNOWN = {"", "yes", "ساختمان_برنا"}
# extra OSM keys that show a commercial or public use, even when building=yes
NONRES_KEYS = ("shop", "amenity", "office", "craft", "tourism", "healthcare")
# words in the name that show a shop, workshop or public service
NONRES_NAME_WORDS = (
    "تعمیرگاه", "مغاز", "بازار", "فروشگاه", "مرکز خرید", "مجتمع تجاری", "پاساژ",
    "نمایشگاه", "مبل", "موبایل", "کارواش", "پمپ بنزین", "پمپ گاز", "جایگاه",
    "سوپرمارکت", "نانوایی", "شیرینی", "رستوران", "فلافل", "کافه", "بانک", "پارکینگ",
    "انبار", "کارگاه", "شهرداری", "مسجد", "مدرسه", "فرهنگسرا", "کلینیک", "درمانگاه",
    "بیمارستان", "آتش نشانی", "آتش‌نشانی", "کتابخانه", "سالن ورزشی", "تالار پذیرایی",
    "هتل", "مجتمع امام", "فروشگاه زنجیره",
)
# cap so one footprint cannot hold a whole neighbourhood
MAX_POP_PER_BUILDING = 400
M2_FLOOR_PER_PERSON = 30.0

# full OSM tags of each building, to find shop / amenity / office on building=yes
raw_tags = {}
for line in open("data/raw_buildings.jsonl"):
    t = json.loads(line)
    raw_tags[t["__osm"]] = t

POP = {r["neighbourhood"]: int(r["population"]) for r in pc_rows}

nb_polys = {}
nb_area = {}
for f in areas_fc["features"]:
    p = f["properties"]
    if str(p.get("level")) != "11":
        continue
    g = shape(f["geometry"])
    g = g if g.is_valid else g.buffer(0)
    nb_polys[p["name"]] = g
    nb_area[p["name"]] = scale(g, xfact=MX, yfact=MY, origin=(0, 0)).area / 1e6

buildings = []
for f in bld_fc["features"]:
    p = f["properties"]
    g = shape(f["geometry"])
    gm = scale(g, xfact=MX, yfact=MY, origin=(0, 0))
    area = float(p.get("area_m2") or 0) or gm.area
    try:
        floors = float(p.get("levels") or 0) or DEFAULT_FLOORS
    except (TypeError, ValueError):
        floors = DEFAULT_FLOORS
    floors = min(floors, 30.0)
    nb = p.get("neighbourhood") or ""
    if not nb:
        pt = g.representative_point()
        for name, pg in nb_polys.items():
            if pg.contains(pt):
                nb = name
                break
    tag = str(p.get("building") or "").strip().lower()
    name = str(p.get("name") or "").strip()
    # extra tags on the same way: shop=furniture, amenity=school, office=company ...
    raw = raw_tags.get(p.get("osm_id", ""), {})
    use_tags = [f"{k}={raw[k]}" for k in NONRES_KEYS if raw.get(k)]
    use_tag = ", ".join(use_tags)
    name_hit = next((w for w in NONRES_NAME_WORDS if w in name), "")
    if use_tag:
        reason = "برچسب مکمل: " + use_tag
        is_res = False
    elif name_hit:
        reason = "نام: " + name_hit
        is_res = False
    elif tag in RESIDENTIAL or tag in UNKNOWN:
        reason = ""
        is_res = True
    else:
        reason = "برچسب ساختمان: " + tag
        is_res = False
    if not is_res:
        rtype = "غیرمسکونی"
    else:
        rtype = "مسکونی" if tag in RESIDENTIAL else "نامشخص"
    buildings.append({
        "osm_id": p.get("osm_id", ""),
        "name": name,
        "neighbourhood": nb,
        "building_tag": tag or "(none)",
        "use_tags": use_tag,
        "area_m2": round(area, 1),
        "levels": floors,
        "geometry": g,
        "floor_area": area * floors,
        "residential_type": rtype,
        "exclude_reason": reason,
        "is_residential": is_res,
    })

kept = [b for b in buildings if b["is_residential"]]
skipped = [b for b in buildings if not b["is_residential"]]

# capacity of each footprint: floor area / 30, never above the hard cap
for b in kept:
    b["capacity"] = min(MAX_POP_PER_BUILDING, b["floor_area"] / M2_FLOOR_PER_PERSON)

cap_sum = defaultdict(float)
floor_sum = defaultdict(float)
for b in kept:
    cap_sum[b["neighbourhood"]] += b["capacity"]
    floor_sum[b["neighbourhood"]] += b["floor_area"]

for b in kept:
    pop = POP.get(b["neighbourhood"], 0)
    cs = cap_sum.get(b["neighbourhood"], 0.0)
    if not cs:
        est = b["capacity"]
    elif cs >= pop:
        est = pop * b["capacity"] / cs
    else:
        est = b["capacity"]
    fs = floor_sum.get(b["neighbourhood"], 0.0)
    b["population_raw"] = round(pop * b["floor_area"] / fs, 1) if fs else 0.0
    b["population_estimate"] = round(est, 1)
    b["cap_applied"] = "بله" if pop > cs else "خیر"
    b["band"] = ("۰ نفر" if est < 1 else "۱ تا ۵ نفر" if est < 5 else
                 "۵ تا ۲۰ نفر" if est < 20 else "بیش از ۲۰ نفر")

feats = [{"type": "Feature",
          "geometry": {"type": "Polygon", "coordinates": [list(map(list, b["geometry"].exterior.coords))]},
          "properties": {k: v for k, v in b.items() if k not in ("geometry", "is_residential")}}
         for b in kept]
json.dump({"type": "FeatureCollection", "features": feats},
          open("out/region17_building_population.geojson", "w"), ensure_ascii=False)

with open("out/region17_building_population.csv", "w", newline="", encoding="utf-8-sig") as fh:
    cols = ["osm_id", "name", "neighbourhood", "building_tag", "use_tags", "residential_type", "area_m2",
            "levels", "floor_area", "population_raw", "population_estimate", "cap_applied", "band"]
    w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    for b in sorted(kept, key=lambda b: -b["population_estimate"]):
        w.writerow(b)

# neighbourhood summary
nb_rows = []
footprint = defaultdict(float)
floors_area = defaultdict(float)
est_sum = defaultdict(float)
count = defaultdict(int)
skip_count = defaultdict(int)
for b in kept:
    nb = b["neighbourhood"]
    footprint[nb] += b["area_m2"]
    floors_area[nb] += b["floor_area"]
    est_sum[nb] += b["population_estimate"]
    count[nb] += 1
for b in skipped:
    skip_count[b["neighbourhood"]] += 1

for nb in sorted(POP, key=lambda n: -POP[n]):
    a = nb_area.get(nb, 0)
    fp = footprint.get(nb, 0)
    nb_rows.append({
        "neighbourhood": nb,
        "population": POP[nb],
        "buildings_residential": count.get(nb, 0),
        "buildings_skipped_nonresidential": skip_count.get(nb, 0),
        "footprint_m2": round(fp),
        "footprint_coverage_pct": round(fp / (a * 1e6) * 100, 2) if a else 0,
        "floor_area_m2": round(floors_area.get(nb, 0)),
        "population_estimate_sum": round(est_sum.get(nb, 0)),
        "population_not_distributed": POP[nb] - round(est_sum.get(nb, 0)),
    })

with open("out/region17_building_population_neighbourhoods.csv", "w", newline="",
          encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=list(nb_rows[0].keys()))
    w.writeheader()
    for r in nb_rows:
        w.writerow(r)

total_fp = sum(footprint.values())
total_area = sum(nb_area.values())
est_total = sum(est_sum.values())
stats = {
    "method": ("جمعیت محله فقط روی قطعه‌های مسکونی OSM پخش شده است. ساختمان با برچسب غیرمسکونی "
               "(مدرسه، فروشگاه، مسجد و مانند آن)، یا برچسب مکمل shop / amenity / office / craft / "
               "tourism / healthcare، یا نامی که کاربری تجاری یا خدماتی را نشان می‌دهد، کنار گذاشته شد. "
               "قطعه‌های بدون برچسب طبقه با میانگین ۴٫۰۸ طبقه شمرده شدند؛ این عدد از تحلیل ۲۸ "
               "(جمعیت شهرداری × ۳۰ مترمربع ÷ زیربنای ساخته‌شدهٔ Overture) به دست آمد. "
               "ظرفیت هر قطعه = زیربنا ÷ ۳۰، "
               "و جمعیت محله به نسبت همین ظرفیت پخش شد؛ اگر ظرفیت محله کم بود، ظرفیت هر قطعه پر شد "
               "و بقیهٔ جمعیت توزیع نشده ماند."),
    "cap_method": (f"سقف هر ساختمان: کمینهٔ {MAX_POP_PER_BUILDING} نفر و یک نفر برای هر "
                   f"{int(M2_FLOOR_PER_PERSON)} مترمربع زیربنا"),
    "assumed_default_floors": DEFAULT_FLOORS,
    "cap_max_per_building": MAX_POP_PER_BUILDING,
    "cap_m2_floor_per_person": M2_FLOOR_PER_PERSON,
    "buildings_total": len(buildings),
    "buildings": len(kept),
    "buildings_skipped_nonresidential": len(skipped),
    "skipped_by_reason": {
        "برچسب مکمل": sum(1 for b in skipped if b["exclude_reason"].startswith("برچسب مکمل")),
        "نام تجاری یا خدماتی": sum(1 for b in skipped if b["exclude_reason"].startswith("نام:")),
        "برچسب ساختمان": sum(1 for b in skipped if b["exclude_reason"].startswith("برچسب ساختمان")),
    },
    "skipped_use_tags": dict(sorted((k, sum(1 for b in skipped if k in b["use_tags"]))
                                    for k in {"shop", "amenity", "office", "craft", "tourism", "healthcare"})),
    "buildings_residential_tagged": sum(1 for b in kept if b["residential_type"] == "مسکونی"),
    "buildings_unknown_use": sum(1 for b in kept if b["residential_type"] == "نامشخص"),
    "neighbourhoods_at_capacity": sum(1 for nb, cs in cap_sum.items() if cs < POP.get(nb, 0)),
    "max_population_estimate": round(max((b["population_estimate"] for b in kept), default=0), 1),
    "neighbourhoods": len(POP),
    "district_km2": round(total_area, 2),
    "mapped_footprint_km2": round(total_fp / 1e6, 3),
    "footprint_coverage_pct": round(total_fp / (total_area * 1e6) * 100, 2) if total_area else 0,
    "population_covered": round(est_total),
    "population_not_distributed": round(sum(POP.values()) - est_total),
    "mean_population_per_building": round(est_total / len(kept), 1) if kept else 0,
    "band_counts": dict(sorted(((k, sum(1 for b in kept if b["band"] == k))
                                for k in {b["band"] for b in kept}), key=lambda kv: kv[0])),
    "top_buildings": sorted(({k: b[k] for k in ("osm_id", "name", "neighbourhood", "building_tag", "use_tags",
                                                "area_m2", "levels", "population_estimate")}
                             for b in kept), key=lambda b: -b["population_estimate"])[:10],
    "neighbourhoods_summary": nb_rows,
    "limits": ("پوشش قطعه‌های ساختمان در OSM کم است و بیشتر قطعه‌ها برچسب کاربری ندارند؛ "
               "برآورد فقط برای ساختمان‌های نقشه‌شده و مسکونی معتبر است."),
}
json.dump(stats, open("out/region17_building_population_stats.json", "w"),
          ensure_ascii=False, indent=1)

print("buildings kept:", len(kept), "skipped non-residential:", len(skipped))
print("max estimate:", stats["max_population_estimate"],
      "neighbourhoods at capacity:", stats["neighbourhoods_at_capacity"])
print("footprint coverage:", stats["footprint_coverage_pct"], "%")
print("population spread:", stats["population_covered"], "of", sum(POP.values()))
for r in nb_rows[:5]:
    print(f"  {r['neighbourhood']}: {r['buildings_residential']} bld, "
          f"{r['footprint_coverage_pct']}% area, {r['population_not_distributed']} people without footprint")
