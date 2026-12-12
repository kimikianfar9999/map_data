"""Public transport access for region 17.

Bus stops and platforms come from data/raw_nodes.jsonl (highway=bus_stop,
public_transport=platform/stop_position, bus_station). For each neighbourhood:
stop count, stops per 1000 people, share of area within 300 m and 500 m of a stop,
and combined access (a key service or a bus stop within 400 m).
Output: out/region17_transit_stops.geojson, out/region17_transit_access.csv,
out/transit_stats.json
"""
import csv
import json
import math

from shapely import union_all, wkt
from shapely.affinity import scale
from shapely.geometry import Point, mapping, shape

poly = wkt.loads(open("data/boundary_17.wkt").read())
areas_fc = json.load(open("data/areas_17.geojson"))
pc_rows = list(csv.DictReader(open("out/region17_percapita.csv", encoding="utf-8-sig")))
poi_rows = list(csv.DictReader(open("out/region17_pois.csv", encoding="utf-8-sig")))

LAT0 = poly.centroid.y
MX = 111320 * math.cos(math.radians(LAT0))
MY = 110574
STOP_TAGS = {"bus_stop", "platform", "stop_position", "bus_station", "tram_stop", "station"}

POP = {r["neighbourhood"]: int(r["population"]) for r in pc_rows}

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


def nb_of(pt):
    for name, g in nb_polys:
        if g.contains(pt):
            return name
    return ""


stops = []
seen = set()
for line in open("data/raw_nodes.jsonl"):
    t = json.loads(line)
    kind = (t.get("highway") if t.get("highway") in STOP_TAGS else
            t.get("public_transport") if t.get("public_transport") in STOP_TAGS else
            t.get("railway") if t.get("railway") in STOP_TAGS else None)
    if not kind:
        continue
    try:
        lon, lat = float(t["__lon"]), float(t["__lat"])
    except (KeyError, TypeError, ValueError):
        continue
    if not poly.contains(Point(lon, lat)):
        continue
    key = (round(lon, 6), round(lat, 6))
    if key in seen:
        continue
    seen.add(key)
    stops.append({
        "osm_id": t.get("__osm", ""),
        "name": t.get("name") or "",
        "kind": kind,
        "lon": lon,
        "lat": lat,
        "shelter": t.get("shelter", ""),
        "ref": t.get("ref", ""),
        "neighbourhood": nb_of(Point(lon, lat)),
    })

feats = [{"type": "Feature",
          "geometry": {"type": "Point", "coordinates": [s["lon"], s["lat"]]},
          "properties": {k: v for k, v in s.items() if k not in ("lon", "lat")}}
         for s in stops]
json.dump({"type": "FeatureCollection", "features": feats},
          open("out/region17_transit_stops.geojson", "w"), ensure_ascii=False)

# coverage buffers in metres
stop_m = [scale(Point(s["lon"], s["lat"]), xfact=MX, yfact=MY, origin=(0, 0)) for s in stops]
records = []
for nb, g in nb_polys:
    gm = scale(g, xfact=MX, yfact=MY, origin=(0, 0))
    cnt = sum(1 for s in stops if s["neighbourhood"] == nb)
    pop = POP.get(nb, 0)
    r300 = gm.intersection(union_all([p.buffer(300) for p in stop_m])).area / gm.area * 100 if stop_m else 0
    r500 = gm.intersection(union_all([p.buffer(500) for p in stop_m])).area / gm.area * 100 if stop_m else 0
    # named stops share
    named = sum(1 for s in stops if s["neighbourhood"] == nb and s["name"])
    shel = sum(1 for s in stops if s["neighbourhood"] == nb and s["shelter"] == "yes")
    records.append({
        "neighbourhood": nb,
        "population": pop,
        "bus_stops": cnt,
        "stops_per_1000": round(cnt / pop * 1000, 2) if pop else 0,
        "named_stops": named,
        "stops_with_shelter": shel,
        "area_within_300m_pct": round(r300, 1),
        "area_within_500m_pct": round(r500, 1),
        "stops_per_km2": round(cnt / nb_area[nb], 1) if nb_area.get(nb) else 0,
    })

records.sort(key=lambda r: r["stops_per_1000"])
with open("out/region17_transit_access.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=list(records[0].keys()))
    w.writeheader()
    for r in records:
        w.writerow(r)

# combined access: key service within 400 m OR bus stop within 400 m
svc_pts = [scale(Point(float(r["lon"]), float(r["lat"])), xfact=MX, yfact=MY, origin=(0, 0))
           for r in poi_rows if r["category_raw"] in ("school", "pharmacy", "park", "bakery")]

combined = {}
for nb, g in nb_polys:
    gm = scale(g, xfact=MX, yfact=MY, origin=(0, 0))
    near = [p.buffer(400) for p in svc_pts + stop_m]
    share = gm.intersection(union_all(near)).area / gm.area * 100 if near else 0
    combined[nb] = round(share, 1)

by_nb = {r["neighbourhood"]: r for r in records}
for nb in combined:
    if nb in by_nb:
        by_nb[nb]["service_or_stop_400m_pct"] = combined[nb]

# rewrite with the combined column
cols = list(records[0].keys())
if "service_or_stop_400m_pct" not in cols:
    cols.append("service_or_stop_400m_pct")
with open("out/region17_transit_access.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    for r in records:
        w.writerow(r)

kinds = {}
for s in stops:
    kinds[s["kind"]] = kinds.get(s["kind"], 0) + 1

stats = {
    "source": "OpenStreetMap data/raw_nodes.jsonl (highway=bus_stop, public_transport=platform/stop_position)",
    "stops": len(stops),
    "by_kind": kinds,
    "named_stops": sum(1 for s in stops if s["name"]),
    "stops_with_shelter": sum(1 for s in stops if s["shelter"] == "yes"),
    "district_stops_per_1000": round(len(stops) / sum(POP.values()) * 1000, 2) if POP else 0,
    "weakest": records[:5],
    "strongest": records[-3:],
    "combined_access_400m": dict(sorted(combined.items(), key=lambda kv: kv[1])),
    "note": "مسیرهای اتوبوس در OSM منطقه ثبت نشده‌اند؛ فقط ایستگاه‌ها شمرده شده‌اند.",
}
json.dump(stats, open("out/transit_stats.json", "w"), ensure_ascii=False, indent=1)

print("stops:", len(stops), kinds)
print("district stops/1000:", stats["district_stops_per_1000"])
for r in records[:6]:
    print(f"  {r['neighbourhood']}: {r['bus_stops']} stops, {r['stops_per_1000']}/1000, "
          f"300m={r['area_within_300m_pct']}% 500m={r['area_within_500m_pct']}% "
          f"svc|stop 400m={r.get('service_or_stop_400m_pct')}%")
