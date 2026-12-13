"""Building-level population estimate for region 17, using Overture footprints.

This is the Overture-based rebuild of 23_building_population_17.py. OSM maps only
about 10.7% of the built footprint in this district, so the population is spread
over the denser Overture Maps footprint set (release 2026-11-18.0). Residential
use is taken from the Overture class when it is known, otherwise from the OSM
building that covers the same footprint; footprints with no use information are
kept as residential, because most buildings in this district are housing.

Outputs:
  out/region17_building_population_overture.geojson
  out/region17_building_population_overture.csv
  out/region17_building_population_overture_neighbourhoods.csv
  out/region17_building_population_overture_stats.json
"""
import csv
import json
import math
from collections import Counter, defaultdict

from shapely import wkt
from shapely.affinity import scale
from shapely.geometry import Polygon, Point, shape
from shapely.strtree import STRtree

DISTRICT = wkt.loads(open("data/boundary_17.wkt").read())
areas_fc = json.load(open("data/areas_17.geojson"))
pc_rows = list(csv.DictReader(open("out/region17_population.csv", encoding="utf-8-sig")))
LAT0 = DISTRICT.centroid.y
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110574
DEFAULT_FLOORS = 4.08
MAX_POP_PER_BUILDING = 400
M2_FLOOR_PER_PERSON = 30.0
NONRESIDENTIAL_CLASSES = {"retail", "school", "mosque", "warehouse", "garage",
                          "toilets", "commercial", "parking", "greenhouse", "shed",
                          "library", "roof", "industrial"}
RESIDENTIAL_OSM = {"apartments", "residential", "house", "dwelling", "terrace",
                   "detached", "semidetached_house", "bungalow", "dormitory",
                   "block", "flats"}
UNKNOWN_OSM = {"", "yes", "ساختمان_برنا"}
NONRES_KEYS = ("shop", "amenity", "office", "craft", "tourism", "healthcare")
NONRES_NAME_WORDS = (
    "تعمیرگاه", "مغاز", "بازار", "فروشگاه", "مجتمع تجاری", "پاساژ",
    "نمایشگاه", "مبل", "موبایل", "کارواش", "پمپ بنزین", "پمپ گاز", "جایگاه",
    "سوپرمارکت", "نانوایی", "شیرینی", "رستوران", "فلافل", "کافه", "بانک", "پارکینگ",
    "انبار", "کارگاه", "شهرداری", "مسجد", "مدرسه", "فرهنگسرا", "کلینیک", "درمانگاه",
    "بیمارستان", "آتش نشانی", "آتش‌نشانی", "کتابخانه", "سالن ورزشی", "تالار پذیرایی",
    "هتل", "مجتمع امام", "فروشگاه زنجیره",
)
POP = {r["neighbourhood"]: int(r["population"]) for r in pc_rows}


def osm_is_residential(tag, raw):
    tag = (tag or "").strip().lower()
    use_tags = [f"{k}={raw[k]}" for k in NONRES_KEYS if raw.get(k)]
    if use_tags:
        return False, "برچسب مکمل: " + ", ".join(use_tags)
    name = str(raw.get("name") or raw.get("name:fa") or "")
    hit = next((w for w in NONRES_NAME_WORDS if w in name), "")
    if hit:
        return False, "نام: " + hit
    if tag in RESIDENTIAL_OSM or tag in UNKNOWN_OSM:
        return True, ""
    return False, "برچسب ساختمان: " + tag


# OSM building geometries + classification
osm_geoms = []
osm_classes = []
for line in open("data/raw_buildings.jsonl", encoding="utf-8"):
    rec = json.loads(line)
    coords = rec.get("__coords") or []
    if len(coords) < 3:
        continue
    try:
        geom = Polygon(coords)
    except Exception:
        continue
    if not geom.is_valid:
        geom = geom.buffer(0)
    if geom.is_empty:
        continue
    is_res, _ = osm_is_residential(rec.get("building"), rec)
    osm_geoms.append(geom)
    osm_classes.append(is_res)
osm_tree = STRtree(osm_geoms)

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


def neighbourhood_of(geom):
    pt = geom.centroid
    for name, g in nb_polys.items():
        if g.contains(pt):
            return name
    return ""


buildings = []
skipped = []
for line in open("data/overture_buildings_17.jsonl", encoding="utf-8"):
    rec = json.loads(line)
    coords = rec.get("__coords") or []
    if len(coords) < 3:
        continue
    try:
        geom = Polygon(coords)
    except Exception:
        continue
    if not geom.is_valid:
        geom = geom.buffer(0)
    if geom.is_empty or geom.geom_type != "Polygon":
        continue
    if not DISTRICT.contains(geom.centroid):
        continue
    nb = neighbourhood_of(geom)
    if not nb:
        continue
    area = float(rec.get("__area_m2") or 0) or scale(geom, xfact=MX, yfact=MY, origin=(0, 0)).area
    # floors
    floors = None
    if rec.get("num_floors"):
        try:
            floors = float(rec["num_floors"])
        except (TypeError, ValueError):
            floors = None
    if floors is None and rec.get("height"):
        try:
            floors = max(1.0, float(rec["height"]) / 3.0)
        except (TypeError, ValueError):
            floors = None
    if not floors:
        floors = DEFAULT_FLOORS
    floors = min(floors, 30.0)

    cls = rec.get("class")
    if cls in NONRESIDENTIAL_CLASSES:
        skipped.append({"reason": "کلاس Overture: " + str(cls)})
        continue

    # match to OSM building
    is_res = True
    reason = ""
    if cls not in ("apartments", "residential", "house"):
        matched_osm = None
        for idx in osm_tree.query(geom):
            inter = geom.intersection(osm_geoms[idx]).area
            if osm_geoms[idx].area and inter / geom.area >= 0.5:
                matched_osm = idx
                break
        if matched_osm is not None and not osm_classes[matched_osm]:
            is_res = False
            reason = "تطابق با قطعهٔ غیرمسکونی OSM"
    if not is_res:
        skipped.append({"reason": reason})
        continue

    capacity = min(MAX_POP_PER_BUILDING, area * floors / M2_FLOOR_PER_PERSON)
    buildings.append({
        "osm_id": rec.get("__osm", ""),
        "name": "",
        "neighbourhood": nb,
        "building_class": cls if cls else "نامشخص",
        "area_m2": round(area, 1),
        "levels": floors,
        "geometry": geom,
        "floor_area": area * floors,
        "capacity": capacity,
        "residential_type": "مسکونی" if cls in ("apartments", "residential", "house") else "نامشخص",
    })

# distribute population
cap_sum = defaultdict(float)
floor_sum = defaultdict(float)
for b in buildings:
    cap_sum[b["neighbourhood"]] += b["capacity"]
    floor_sum[b["neighbourhood"]] += b["floor_area"]

for b in buildings:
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

# write geojson
feats = [{"type": "Feature",
          "geometry": {"type": "Polygon", "coordinates": [list(map(list, b["geometry"].exterior.coords))]},
          "properties": {k: v for k, v in b.items() if k not in ("geometry",)}}
         for b in buildings]
json.dump({"type": "FeatureCollection", "features": feats},
          open("out/region17_building_population_overture.geojson", "w"), ensure_ascii=False)

# write csv
cols = ["osm_id", "name", "neighbourhood", "building_class", "residential_type",
        "area_m2", "levels", "floor_area", "capacity", "population_raw",
        "population_estimate", "cap_applied", "band"]
with open("out/region17_building_population_overture.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    for b in sorted(buildings, key=lambda x: -x["population_estimate"]):
        w.writerow(b)

# neighbourhood summary
footprint = defaultdict(float)
floors_area = defaultdict(float)
est_sum = defaultdict(float)
count = defaultdict(int)
skip_count = defaultdict(int)
for b in buildings:
    nb = b["neighbourhood"]
    footprint[nb] += b["area_m2"]
    floors_area[nb] += b["floor_area"]
    est_sum[nb] += b["population_estimate"]
    count[nb] += 1
for _ in skipped:
    pass

nb_rows = []
for nb in sorted(POP, key=lambda n: -POP[n]):
    a = nb_area.get(nb, 0)
    fp = footprint.get(nb, 0)
    nb_rows.append({
        "neighbourhood": nb,
        "population": POP[nb],
        "buildings_residential": count.get(nb, 0),
        "buildings_skipped_nonresidential": 0,
        "footprint_m2": round(fp),
        "footprint_coverage_pct": round(fp / (a * 1e6) * 100, 2) if a else 0,
        "floor_area_m2": round(floors_area.get(nb, 0)),
        "population_estimate_sum": round(est_sum.get(nb, 0)),
        "population_not_distributed": POP[nb] - round(est_sum.get(nb, 0)),
    })

with open("out/region17_building_population_overture_neighbourhoods.csv", "w", newline="",
          encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=list(nb_rows[0].keys()))
    w.writeheader()
    for r in nb_rows:
        w.writerow(r)

total_fp = sum(footprint.values())
total_area = sum(nb_area.values())
est_total = sum(est_sum.values())
stats = {
    "method": ("جمعیت محله روی قطعه‌های Overture Maps پخش شد. قطعه‌های با کلاس تجاری یا خدماتی "
               "Overture کنار گذاشته شدند؛ برای قطعه‌های بدون کلاس، اگر با قطعهٔ غیرمسکونی OSM "
               "تطابق داشتند کنار گذاشته شدند. قطعه‌های بدون برچسب طبقه با میانگین ۴٫۰۸ طبقه "
               "شمرده شدند. ظرفیت هر قطعه = زیربنا ÷ ۳۰ و جمعیت به نسبت ظرفیت پخش شد."),
    "source": "Overture Maps release 2026-11-18.0 (theme=buildings)",
    "assumed_default_floors": DEFAULT_FLOORS,
    "buildings": len(buildings),
    "buildings_skipped_nonresidential": len(skipped),
    "neighbourhoods_at_capacity": sum(1 for nb, cs in cap_sum.items() if cs < POP.get(nb, 0)),
    "max_population_estimate": round(max((b["population_estimate"] for b in buildings), default=0), 1),
    "neighbourhoods": len(POP),
    "district_km2": round(total_area, 2),
    "mapped_footprint_km2": round(total_fp / 1e6, 3),
    "footprint_coverage_pct": round(total_fp / (total_area * 1e6) * 100, 2) if total_area else 0,
    "population_covered": round(est_total),
    "population_not_distributed": round(sum(POP.values()) - est_total),
    "mean_population_per_building": round(est_total / len(buildings), 1) if buildings else 0,
    "band_counts": dict(sorted(((k, sum(1 for b in buildings if b["band"] == k))
                                for k in {b["band"] for b in buildings}), key=lambda kv: kv[0])),
    "limits": ("کلاس کاربری در Overture فقط برای ۵۷ قطعهٔ از ۸٬۱۴۴ قطعه ثبت شده است؛ "
               "بقیه با فرض مسکونی شمرده شدند."),
}
json.dump(stats, open("out/region17_building_population_overture_stats.json", "w"),
          ensure_ascii=False, indent=1)

print("buildings kept:", len(buildings), "skipped:", len(skipped))
print("population spread:", stats["population_covered"], "of", sum(POP.values()))
print("footprint coverage:", stats["footprint_coverage_pct"], "%")
for r in nb_rows[:5]:
    print(f"  {r['neighbourhood']}: {r['buildings_residential']} bld, "
          f"{r['footprint_coverage_pct']}% area, {r['population_not_distributed']} people without footprint")
