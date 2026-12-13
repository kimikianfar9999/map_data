"""Passage (street) quality for region 17.

Grades every OSM street segment from its physical tags and reports quality per
neighbourhood and for the whole district:

- surface: asphalt / other paved / unpaved / unknown
- lighting (lit): lit / unlit / unknown
- sidewalk: yes / no / unknown
- width: present / absent
- lane markings: yes / no / unknown
- smoothness: good / intermediate / bad / unknown
- name: named / unnamed

Quality index (0..100) = 0.45*asphalt + 0.25*lit + 0.15*sidewalk + 0.15*width,
all shares of street length. An index is low when tags are missing, so the
`tagged_surface_pct` column and the note show how much is real data.

Outputs:
- out/region17_passage_quality.csv  (per neighbourhood, sorted best to worst)
- out/passage_quality_stats.json    (district totals, by class, ranking)
"""
import csv
import json
import math
from collections import Counter, defaultdict

from shapely import wkt
from shapely.affinity import scale
from shapely.geometry import LineString, Point, shape

poly = wkt.loads(open("data/boundary_17.wkt").read())
areas_fc = json.load(open("data/areas_17.geojson"))
roads = [json.loads(l) for l in open("data/raw_roads.jsonl")]

LAT0 = poly.centroid.y
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110574

nb_polys = []
nb_area = {}
for f in areas_fc["features"]:
    p = f["properties"]
    if str(p.get("level")) != "11":
        continue
    g = shape(f["geometry"])
    g = g if g.is_valid else g.buffer(0)
    nb_polys.append((p["name"], g))
    nb_area[p["name"]] = scale(g, xfact=MX, yfact=MY, origin=(0, 0)).area / 1e6


def nb_of(lon, lat):
    pt = Point(lon, lat)
    for name, g in nb_polys:
        if g.contains(pt):
            return name
    return ""


PAVED = {"concrete", "paving_stones", "paving_stone", "concrete:plates", "concrete:lanes",
         "sett", "cobblestone", "unhewn_cobblestone", "metal", "wood", "bricks"}
UNPAVED = {"unpaved", "gravel", "fine_gravel", "pebblestone", "compacted", "dirt", "earth",
           "ground", "grass", "sand", "mud"}
PEDESTRIAN = {"footway", "steps", "path", "pedestrian", "cycleway", "corridor"}
DRIVABLE = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified",
            "residential", "living_street", "service", "road", "busway",
            "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link"}


def surface_class(s):
    if not s:
        return "unknown"
    s = s.strip().lower()
    if s == "asphalt":
        return "asphalt"
    if s in PAVED:
        return "paved_other"
    if s in UNPAVED:
        return "unpaved"
    return "unknown"


def lit_class(v):
    v = (v or "").strip().lower()
    return "lit" if v == "yes" else ("unlit" if v == "no" else "unknown")


def sidewalk_class(v):
    v = (v or "").strip().lower()
    if not v:
        return "unknown"
    if v in ("no", "none"):
        return "no"
    return "yes"


def width_ok(v):
    try:
        return float(str(v).replace("m", "").strip()) > 0
    except (TypeError, ValueError):
        return False


def smooth_class(v):
    v = (v or "").strip().lower()
    if v in ("excellent", "good"):
        return "good"
    if v == "intermediate":
        return "intermediate"
    if v in ("bad", "very_bad", "horrible", "very_horrible", "impassable"):
        return "bad"
    return "unknown"


def part_len(coords):
    return sum(math.hypot((x2 - x1) * MX, (y2 - y1) * MY)
               for (x1, y1), (x2, y2) in zip(coords, coords[1:]))


# accumulator: each value is length in metres unless it is a count
def new_acc():
    return defaultdict(float)


def add(acc, L, road, cls, L_for_quality=True):
    sc = surface_class(road.get("surface"))
    lit = lit_class(road.get("lit"))
    sw = sidewalk_class(road.get("sidewalk"))
    wd = width_ok(road.get("width"))
    lm = (road.get("lane_markings") or "").strip().lower()
    named = bool(road.get("name") or road.get("name:en"))
    acc["len"] += L
    acc["cls_" + cls] += L
    acc["surf_" + sc] += L
    acc["lit_" + lit] += L
    acc["sidewalk_" + sw] += L
    acc["width_yes" if wd else "width_no"] += L
    if lm == "yes":
        acc["markings_yes"] += L
    elif lm == "no":
        acc["markings_no"] += L
    else:
        acc["markings_unknown"] += L
    acc["smooth_" + smooth_class(road.get("smoothness"))] += L
    acc["named" if named else "unnamed"] += L
    acc["segments"] += 1


nb_acc = defaultdict(new_acc)
dist = new_acc()
dist_cls = {"drivable": new_acc(), "pedestrian": new_acc()}

for r in roads:
    coords = r.get("__coords") or []
    if len(coords) < 2:
        continue
    g = LineString(coords)
    if not g.intersects(poly):
        continue
    gi = g.intersection(poly)
    parts = [gi] if gi.geom_type == "LineString" else list(getattr(gi, "geoms", []))
    cls = "drivable" if (r.get("highway") or "") in DRIVABLE else \
          ("pedestrian" if (r.get("highway") or "") in PEDESTRIAN else "other")
    for ln in parts:
        if ln.geom_type != "LineString" or ln.is_empty:
            continue
        xy = list(ln.coords)
        L = part_len(xy)
        if L < 1:
            continue
        mid = ln.interpolate(0.5, normalized=True)
        nb = nb_of(mid.x, mid.y)
        add(dist, L, r, cls)
        if cls in dist_cls:
            add(dist_cls[cls], L, r, cls)
        if nb:
            add(nb_acc[nb], L, r, cls)


def pct(acc, key):
    return round(acc.get(key, 0) / acc["len"] * 100, 1) if acc["len"] else 0


def quality_index(acc):
    if not acc["len"]:
        return 0.0
    return round(100 * (0.45 * acc.get("surf_asphalt", 0) / acc["len"]
                       + 0.25 * acc.get("lit_lit", 0) / acc["len"]
                       + 0.15 * acc.get("sidewalk_yes", 0) / acc["len"]
                       + 0.15 * acc.get("width_yes", 0) / acc["len"]), 1)


records = []
for nb, acc in nb_acc.items():
    records.append({
        "neighbourhood": nb,
        "area_km2": round(nb_area.get(nb, 0), 2),
        "street_km": round(acc["len"] / 1000, 2),
        "drivable_km": round(acc.get("cls_drivable", 0) / 1000, 2),
        "pedestrian_km": round(acc.get("cls_pedestrian", 0) / 1000, 2),
        "segments": int(acc["segments"]),
        "asphalt_pct": pct(acc, "surf_asphalt"),
        "paved_other_pct": pct(acc, "surf_paved_other"),
        "unpaved_pct": pct(acc, "surf_unpaved"),
        "surface_unknown_pct": pct(acc, "surf_unknown"),
        "tagged_surface_pct": round(100 - pct(acc, "surf_unknown"), 1),
        "lit_pct": pct(acc, "lit_lit"),
        "sidewalk_pct": pct(acc, "sidewalk_yes"),
        "width_pct": pct(acc, "width_yes"),
        "lane_markings_pct": pct(acc, "markings_yes"),
        "named_pct": pct(acc, "named"),
        "quality_index": quality_index(acc),
    })

records.sort(key=lambda r: (-r["quality_index"], -r["asphalt_pct"]))

cols = ["neighbourhood", "area_km2", "street_km", "drivable_km", "pedestrian_km", "segments",
        "asphalt_pct", "paved_other_pct", "unpaved_pct", "surface_unknown_pct",
        "tagged_surface_pct", "lit_pct", "sidewalk_pct", "width_pct", "lane_markings_pct",
        "named_pct", "quality_index"]
with open("out/region17_passage_quality.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=cols)
    w.writeheader()
    for r in records:
        w.writerow(r)


def dist_summary(acc):
    return {
        "street_km": round(acc["len"] / 1000, 1),
        "segments": int(acc["segments"]),
        "quality_index": quality_index(acc),
        "surface_km": {k: round(acc.get("surf_" + k, 0) / 1000, 1)
                       for k in ("asphalt", "paved_other", "unpaved", "unknown")},
        "surface_pct": {k: pct(acc, "surf_" + k)
                        for k in ("asphalt", "paved_other", "unpaved", "unknown")},
        "tagged_surface_pct": round(100 - pct(acc, "surf_unknown"), 1),
        "lit_pct": pct(acc, "lit_lit"),
        "unlit_pct": pct(acc, "lit_unlit"),
        "lit_unknown_pct": pct(acc, "lit_unknown"),
        "sidewalk_pct": pct(acc, "sidewalk_yes"),
        "no_sidewalk_pct": pct(acc, "sidewalk_no"),
        "width_pct": pct(acc, "width_yes"),
        "lane_markings_pct": pct(acc, "markings_yes"),
        "named_pct": pct(acc, "named"),
        "smoothness_km": {k: round(acc.get("smooth_" + k, 0) / 1000, 1)
                          for k in ("good", "intermediate", "bad", "unknown")},
    }


stats = {
    "district": dist_summary(dist),
    "by_class": {k: dist_summary(v) for k, v in dist_cls.items()},
    "weights": {"asphalt": 0.45, "lit": 0.25, "sidewalk": 0.15, "width": 0.15},
    "neighbourhoods": records,
    "best": records[:3],
    "worst": records[-3:],
    "note": "شاخص کیفیت فقط از برچسب‌های OSM ساخته شده است. اگر برچسبی نباشد، در ستون "
            "سهم ناشناخته شمرده می‌شود، نه ضعیف. سهم پوشش روسازی در tagged_surface_pct آمده است.",
}
json.dump(stats, open("out/passage_quality_stats.json", "w"), ensure_ascii=False, indent=1)

d = stats["district"]
print(f"streets {d['street_km']} km, {d['segments']} segments")
print(f"quality index {d['quality_index']} | asphalt {d['surface_pct']['asphalt']}% "
      f"| surface tagged {d['tagged_surface_pct']}% | lit {d['lit_pct']}% "
      f"| sidewalk {d['sidewalk_pct']}% | width {d['width_pct']}%")
print("\nNeighbourhoods by quality index:")
for r in records:
    print(f"  {r['neighbourhood']}: idx={r['quality_index']} asphalt={r['asphalt_pct']}% "
          f"lit={r['lit_pct']}% sidewalk={r['sidewalk_pct']}% tagged={r['tagged_surface_pct']}%")
