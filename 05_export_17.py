"""Exports: Excel workbook, interactive Leaflet map, Persian HTML/MD report."""
import csv
import json
import html
from collections import Counter, defaultdict
from datetime import date
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.utils import get_column_letter

rows = list(csv.DictReader(open("out/region17_pois.csv", encoding="utf-8-sig")))
streets = list(csv.DictReader(open("out/region17_streets.csv", encoding="utf-8-sig")))
stats = json.load(open("out/stats.json"))
areas = json.load(open("data/areas_17_meta.json"))
areas_fc = json.load(open("data/areas_17.geojson"))
street_names = sorted({r["name"] for r in streets if r["name"]})
bld_stats = json.load(open("out/buildings_stats.json"))
access = json.load(open("out/access.json"))
blds = list(csv.DictReader(open("out/region17_buildings.csv", encoding="utf-8-sig")))
addrs = list(csv.DictReader(open("out/region17_addresses.csv", encoding="utf-8-sig")))
walk_stats = json.load(open("out/walk_stats.json"))
bld_fc = json.load(open("out/region17_buildings.geojson"))
walk_fc = json.load(open("out/region17_walk.geojson"))
addr_fc = json.load(open("out/region17_addresses.geojson"))
heat_fc = json.load(open("out/region17_heat.geojson"))
heat_stats = json.load(open("out/heat_stats.json"))
gap_rows = list(csv.DictReader(open("out/region17_gap.csv", encoding="utf-8-sig")))
gap_by = {r["neighbourhood"]: r for r in gap_rows}
pc_rows = list(csv.DictReader(open("out/region17_percapita.csv", encoding="utf-8-sig")))
pc_by = {r["neighbourhood"]: r for r in pc_rows}

HDR = {
    "name": "نام", "name_en": "نام لاتین", "group": "گروه", "category": "نوع",
    "category_raw": "کد نوع", "lat": "عرض جغرافیایی", "lon": "طول جغرافیایی",
    "has_name": "دارای نام", "neighbourhood": "محله", "zone": "ناحیه",
    "area_osm_id": "شناسه محدوده", "addr:street": "خیابان", "addr:housenumber": "پلاک",
    "addr:postcode": "کد پستی", "phone": "تلفن", "mobile": "موبایل",
    "contact:phone": "تلفن تماس", "website": "وبگاه", "contact:website": "وبگاه تماس",
    "email": "ایمیل", "contact:email": "ایمیل تماس", "opening_hours": "ساعت کاری",
    "operator": "بهره‌بردار", "brand": "برند", "cuisine": "نوع آشپزی", "capacity": "ظرفیت",
    "wheelchair": "دسترسی ویلچر", "religion": "دین", "denomination": "شاخه",
    "healthcare:speciality": "تخصص", "beds": "تعداد تخت", "description": "توضیح",
    "wikipedia": "ویکی‌پدیا", "wikidata": "ویکی‌داده", "internet_access": "اینترنت",
    "outdoor_seating": "فضای باز", "takeaway": "بیرون‌بر", "delivery": "ارسال",
    "area_m2": "مساحت (مترمربع)", "osm_id": "شناسه OSM", "other_tags": "سایر برچسب‌ها",
    "type": "نوع معبر", "highway": "کد معبر", "length_m": "طول (متر)", "lanes": "تعداد خط",
    "surface": "روسازی", "oneway": "یک‌طرفه", "maxspeed": "سرعت مجاز", "bridge": "پل",
    "tunnel": "تونل", "building": "نوع ساختمان", "levels": "تعداد طبقه",
    "housenumber": "پلاک", "street": "خیابان", "postcode": "کد پستی", "city": "شهر",
    "area": "محدوده", "school_count": "تعداد مدرسه", "pharmacy_count": "تعداد داروخانه",
    "park_count": "تعداد پارک", "bakery_count": "تعداد نانوایی",
    "school_pct_400": "مدرسه در ۴۰۰ متر (٪)", "pharmacy_pct_400": "داروخانه در ۴۰۰ متر (٪)",
    "park_pct_400": "پارک در ۴۰۰ متر (٪)", "bakery_pct_400": "نانوایی در ۴۰۰ متر (٪)",
    "school_pct_800": "مدرسه در ۸۰۰ متر (٪)", "pharmacy_pct_800": "داروخانه در ۸۰۰ متر (٪)",
    "park_pct_800": "پارک در ۸۰۰ متر (٪)", "bakery_pct_800": "نانوایی در ۸۰۰ متر (٪)",
    "any_pct_400": "همه خدمات در ۴۰۰ متر (٪)", "any_pct_800": "همه خدمات در ۸۰۰ متر (٪)",
    "per_km2": "تراکم در هر کیلومترمربع", "total": "تعداد رکورد",
}

COLS = ["name", "name_en", "category", "category_raw", "neighbourhood", "zone", "lat", "lon", "addr:street",
        "addr:housenumber", "phone", "mobile", "website", "email", "opening_hours",
        "operator", "brand", "cuisine", "wheelchair", "area_m2", "description",
        "wikipedia", "wikidata", "osm_id", "other_tags"]
SCOLS = ["name", "name_en", "type", "highway", "length_m", "lanes", "surface", "oneway",
         "maxspeed", "bridge", "tunnel", "lat", "lon", "osm_id"]

HEAD_FILL = PatternFill("solid", fgColor="1F4E78")
HEAD_FONT = Font(color="FFFFFF", bold=True, size=11)

def sheet(wb, title, cols, data):
    ws = wb.create_sheet(title[:31])
    ws.sheet_view.rightToLeft = True
    ws.freeze_panes = "A2"
    for i, c in enumerate(cols, 1):
        cell = ws.cell(row=1, column=i, value=HDR.get(c, c))
        cell.fill = HEAD_FILL
        cell.font = HEAD_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.column_dimensions[get_column_letter(i)].width = 28 if c in ("name", "other_tags", "description") else 16
    for r_i, rec in enumerate(data, 2):
        for c_i, c in enumerate(cols, 1):
            v = rec.get(c, "")
            if c in ("lat", "lon", "area_m2", "length_m") and v not in ("", None):
                try:
                    v = float(v)
                except ValueError:
                    pass
            ws.cell(row=r_i, column=c_i, value=v)
    ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{len(data) + 1}"
    return ws

wb = Workbook()
wb.remove(wb.active)

# ---- summary sheet
ws = wb.create_sheet("خلاصه")
ws.sheet_view.rightToLeft = True
ws.column_dimensions["A"].width = 46
ws.column_dimensions["B"].width = 22
ws.column_dimensions["C"].width = 22
ws["A1"] = "استخراج داده‌های منطقه ۱۷ شهرداری تهران"
ws["A1"].font = Font(bold=True, size=16, color="1F4E78")
ws.merge_cells("A1:C1")
meta = [
    ("مساحت محدوده (کیلومترمربع)", "۸٫۲"),
    ("مرکز تقریبی", "۳۵٫۶۵۶۶ شمالی، ۵۱٫۳۶۲۵ شرقی"),
    ("تاریخ استخراج", date.today().isoformat()),
    ("منبع داده", "OpenStreetMap (پایگاه داده آزاد، استخراج ایران)"),
    ("تعداد کل رکوردها", stats["total"]),
    ("رکوردهای دارای نام", stats["named"]),
    ("تعداد قطعه خیابان", stats["streets"]),
    ("تعداد نام خیابان یکتا", stats["street_names"]),
    ("طول شبکه معابر (کیلومتر)", stats["street_km"]),
    ("طول پیاده‌رو و مسیر (کیلومتر)", stats["walk_km"]),
    ("ساختمان با قطعهٔ زمین", bld_stats["buildings"]),
    ("نقاط آدرس", bld_stats["addresses"]),
    ("رکوردهای دارای تلفن", stats["with_phone"]),
    ("رکوردهای دارای وبگاه", stats["with_web"]),
    ("رکوردهای دارای ساعت کاری", stats["with_hours"]),
    ("رکوردهای دارای آدرس", stats["with_addr"]),
]
r0 = 3
ws.cell(row=r0, column=1, value="مشخصات کلی").font = Font(bold=True, size=12)
for i, (k, v) in enumerate(meta, r0 + 1):
    ws.cell(row=i, column=1, value=k).font = Font(bold=True)
    ws.cell(row=i, column=2, value=v)

start = r0 + len(meta) + 3
ws.cell(row=start, column=1, value="تعداد رکورد به تفکیک گروه").font = Font(bold=True, size=12)
ws.cell(row=start + 1, column=1, value="گروه")
ws.cell(row=start + 1, column=2, value="تعداد")
for c in ("A", "B"):
    ws[f"{c}{start + 1}"].fill = HEAD_FILL
    ws[f"{c}{start + 1}"].font = HEAD_FONT
for i, (g, n) in enumerate(stats["groups"].items(), start + 2):
    ws.cell(row=i, column=1, value=g)
    ws.cell(row=i, column=2, value=n)

start2 = start + len(stats["groups"]) + 5
ws.cell(row=start2, column=1, value="تعداد رکورد به تفکیک نوع (۲۰ مورد پرتکرار)").font = Font(bold=True, size=12)
ws.cell(row=start2 + 1, column=1, value="گروه")
ws.cell(row=start2 + 1, column=2, value="نوع")
ws.cell(row=start2 + 1, column=3, value="تعداد")
for c in ("A", "B", "C"):
    ws[f"{c}{start2 + 1}"].fill = HEAD_FILL
    ws[f"{c}{start2 + 1}"].font = HEAD_FONT
for i, c in enumerate(stats["cats"][:20], start2 + 2):
    ws.cell(row=i, column=1, value=c["group"])
    ws.cell(row=i, column=2, value=c["cat"])
    ws.cell(row=i, column=3, value=c["n"])

# ---- data sheets
by_group = defaultdict(list)
for r in rows:
    by_group[r["group"]].append(r)
for g in stats["groups"]:
    data = by_group.get(g, [])
    if data:
        sheet(wb, g, COLS, data)
sheet(wb, "همه رکوردها", COLS, rows)
sheet(wb, "خیابان‌ها", SCOLS, streets)
sheet(wb, "محله‌ها", ["name", "level", "total", "per_km2", "osm_id"],
      [{"name": a["name"], "level": a["level"], "total": a["total"],
        "per_km2": a["per_km2"], "osm_id": a["osm_id"]} for a in stats["areas"]])
sheet(wb, "ساختمان‌ها", ["osm_id", "name", "building", "levels", "addr:street",
                         "addr:housenumber", "addr:postcode", "area_m2", "lat", "lon"], blds)
sheet(wb, "نقاط آدرس", ["osm_id", "housenumber", "street", "postcode", "city", "lat", "lon"],
      addrs)
ACOLS = ["area", "level", "school_count", "school_pct_400", "school_pct_800",
         "pharmacy_count", "pharmacy_pct_400", "pharmacy_pct_800",
         "park_count", "park_pct_400", "park_pct_800",
         "bakery_count", "bakery_pct_400", "bakery_pct_800",
         "any_pct_400", "any_pct_800"]
sheet(wb, "دسترسی", ACOLS, access["rows"])
wb.save("out/region17_pois.xlsx")
print("xlsx sheets:", len(wb.sheetnames))

# ---------------------------------------------------------------- map
pts = [[float(r["lat"]), float(r["lon"]), r["name"] or "(بدون نام)", r["category"],
        r["group"], r["phone"] or r["mobile"] or r["contact:phone"], 
        r["website"] or r["contact:website"], r["osm_id"], r["neighbourhood"]] for r in rows]
groups = list(stats["groups"])
colors = ["#e6194b", "#3cb44b", "#ffe119", "#4363d8", "#f58231", "#911eb4", "#46f0f0",
          "#f032e6", "#bcf60c", "#fabebe", "#008080", "#e6beff", "#9a6324", "#fffac8",
          "#800000", "#aaffc3", "#808000", "#ffd8b1", "#000075", "#808080"]
cmap = {g: colors[i % len(colors)] for i, g in enumerate(groups)}
boundary = json.load(open("data/boundary_17.geojson"))
areas_json = json.load(open("data/areas_17.geojson"))
for f in areas_json["features"]:
    f["properties"]["walk_km"] = walk_stats["walk_areas_km"].get(f["properties"]["name"], 0)
areas_fc = areas_json
gap_areas_json = json.loads(json.dumps(areas_json))
for f in gap_areas_json["features"]:
    r = gap_by.get(f["properties"]["name"], {})
    try:
        f["properties"]["gap_score"] = float(r.get("gap_score", 0) or 0)
    except (TypeError, ValueError):
        f["properties"]["gap_score"] = 0.0
    f["properties"]["gap_zero_types"] = r.get("zero_types", "-")
    f["properties"]["gap_service_per_km2"] = r.get("service_per_km2", "")
    f["properties"]["gap_service_pois"] = r.get("service_pois", "")
    f["properties"]["gap_any_pct_400"] = r.get("any_pct_400", "")
gap_areas_fc = gap_areas_json
pc_areas_json = json.loads(json.dumps(areas_json))
for f in pc_areas_json["features"]:
    r = pc_by.get(f["properties"]["name"], {})
    try:
        f["properties"]["pc_service_per_1000"] = float(r.get("service_per_1000", 0) or 0)
    except (TypeError, ValueError):
        f["properties"]["pc_service_per_1000"] = 0.0
    f["properties"]["pc_population"] = r.get("population", "")
    f["properties"]["pc_service_pois"] = r.get("service_pois", "")
    f["properties"]["pc_school_per_1000"] = r.get("school_per_1000", "")
    f["properties"]["pc_pharmacy_per_1000"] = r.get("pharmacy_per_1000", "")
    f["properties"]["pc_park_per_1000"] = r.get("park_per_1000", "")
    f["properties"]["pc_bakery_per_1000"] = r.get("bakery_per_1000", "")
pc_areas_fc = pc_areas_json

# ---- equity, network quality, transit stops, isochrones
def num(d, k, default=0.0):
    try:
        return float(d.get(k, "") or default)
    except (TypeError, ValueError):
        return default

eq_rows = list(csv.DictReader(open("out/region17_equity.csv", encoding="utf-8-sig")))
eq_by = {r["neighbourhood"]: r for r in eq_rows}
nq_rows = list(csv.DictReader(open("out/region17_network_quality.csv", encoding="utf-8-sig")))
nq_by = {r["neighbourhood"]: r for r in nq_rows}
transit_fc = json.load(open("out/region17_transit_stops.geojson"))
iso_fc = json.load(open("out/region17_isochrones.geojson"))

def round_geom(g, nd=5):
    if g["type"] == "GeometryCollection":
        return {"type": g["type"], "geometries": [round_geom(x, nd) for x in g["geometries"]]}
    def rr(c):
        if isinstance(c[0], (int, float)):
            return [round(c[0], nd), round(c[1], nd)]
        return [rr(x) for x in c]
    return {"type": g["type"], "coordinates": rr(g["coordinates"])}

for f in iso_fc["features"]:
    f["geometry"] = round_geom(f["geometry"])

eq_areas_json = json.loads(json.dumps(areas_json))
for f in eq_areas_json["features"]:
    r = eq_by.get(f["properties"]["name"], {})
    f["properties"]["eq_priority"] = num(r, "priority_score")
    f["properties"]["eq_deficit"] = num(r, "coverage_deficit")
    f["properties"]["eq_population"] = r.get("population", "")
    f["properties"]["eq_service_per_1000"] = num(r, "service_per_1000")
    f["properties"]["eq_coverage_5min"] = num(r, "isochrone_5min_pct")
    f["properties"]["eq_services_to_median"] = r.get("services_to_median", "")
eq_areas_fc = eq_areas_json

nq_areas_json = json.loads(json.dumps(areas_json))
for f in nq_areas_json["features"]:
    r = nq_by.get(f["properties"]["name"], {})
    f["properties"]["nq_dead_pct"] = num(r, "dead_end_length_pct")
    f["properties"]["nq_dead_per_km2"] = num(r, "dead_end_per_km2")
    f["properties"]["nq_nodes"] = r.get("nodes", "")
    f["properties"]["nq_unnamed_pct"] = num(r, "unnamed_edges_pct")
    f["properties"]["nq_mean_degree"] = r.get("mean_degree", "")
nq_areas_fc = nq_areas_json

gr_rows = list(csv.DictReader(open("out/region17_green_percapita.csv", encoding="utf-8-sig")))
gr_by = {r["neighbourhood"]: r for r in gr_rows}
gr_areas_json = json.loads(json.dumps(areas_json))
for f in gr_areas_json["features"]:
    r = gr_by.get(f["properties"]["name"], {})
    f["properties"]["gr_m2_per_person"] = num(r, "green_m2_per_person")
    f["properties"]["gr_population"] = r.get("population", "")
    f["properties"]["gr_area_ha"] = num(r, "green_area_ha")
    f["properties"]["gr_sites"] = r.get("green_sites", "")
    f["properties"]["gr_sites_per_1000"] = num(r, "green_sites_per_1000")
gr_areas_fc = gr_areas_json

pq_stats = json.load(open("out/passage_quality_stats.json"))
pq_rows = list(csv.DictReader(open("out/region17_passage_quality.csv", encoding="utf-8-sig")))
pq_by = {r["neighbourhood"]: r for r in pq_rows}
pq_areas_json = json.loads(json.dumps(areas_json))
for f in pq_areas_json["features"]:
    r = pq_by.get(f["properties"]["name"], {})
    f["properties"]["pq_quality"] = num(r, "quality_index")
    f["properties"]["pq_asphalt_pct"] = num(r, "asphalt_pct")
    f["properties"]["pq_lit_pct"] = num(r, "lit_pct")
    f["properties"]["pq_sidewalk_pct"] = num(r, "sidewalk_pct")
    f["properties"]["pq_width_pct"] = num(r, "width_pct")
    f["properties"]["pq_tagged_pct"] = num(r, "tagged_surface_pct")
    f["properties"]["pq_named_pct"] = num(r, "named_pct")
    f["properties"]["pq_street_km"] = num(r, "street_km")
    f["properties"]["pq_segments"] = r.get("segments", "")
pq_areas_fc = pq_areas_json

ci_stats = json.load(open("out/culture_identity_stats.json"))
ci_rows = list(csv.DictReader(open("out/region17_culture_identity.csv", encoding="utf-8-sig")))
ci_by = {r["neighbourhood"]: r for r in ci_rows}
ci_areas_json = json.loads(json.dumps(areas_json))
for f in ci_areas_json["features"]:
    r = ci_by.get(f["properties"]["name"], {})
    f["properties"]["ci_culture_places"] = r.get("culture", "")
    f["properties"]["ci_culture_per_10k"] = num(r, "culture_per_10k")
    f["properties"]["ci_access_500m"] = num(r, "access_500m_pct")
    f["properties"]["ci_median_distance_m"] = num(r, "median_distance_m")
    f["properties"]["ci_culture_variety"] = num(r, "culture_variety")
    f["properties"]["ci_third"] = r.get("third", "")
    f["properties"]["ci_culture_raw"] = num(r, "culture_raw")
    f["properties"]["ci_culture"] = num(r, "culture_adj")
    f["properties"]["ci_culture_rank"] = r.get("culture_rank", "")
    f["properties"]["ci_heritage"] = r.get("heritage", "")
    f["properties"]["ci_heritage_per_km2"] = num(r, "heritage_per_km2")
    f["properties"]["ci_anchors"] = r.get("anchors", "")
    f["properties"]["ci_anchors_per_10k"] = num(r, "anchors_per_10k")
    f["properties"]["ci_named_street_pct"] = num(r, "named_street_pct")
    f["properties"]["ci_named_poi_pct"] = num(r, "named_poi_pct")
    f["properties"]["ci_identity_raw"] = num(r, "identity_raw")
    f["properties"]["ci_identity"] = num(r, "identity_adj")
    f["properties"]["ci_identity_rank"] = r.get("identity_rank", "")
    f["properties"]["ci_mapping_intensity"] = num(r, "mapping_intensity")
    f["properties"]["ci_coverage_adjust"] = num(r, "coverage_adjust")
ci_areas_fc = ci_areas_json

tp_stats = json.load(open("out/trust_proxy_stats.json"))
tp_rows = list(csv.DictReader(open("out/region17_trust_proxy.csv", encoding="utf-8-sig")))
tp_by = {r["neighbourhood"]: r for r in tp_rows}
tp_areas_json = json.loads(json.dumps(areas_json))
for f in tp_areas_json["features"]:
    r = tp_by.get(f["properties"]["name"], {})
    f["properties"]["tp_institutions"] = r.get("institutions", "")
    f["properties"]["tp_inst_per_10k"] = num(r, "inst_per_10k")
    f["properties"]["tp_institution_types"] = r.get("institution_types", "")
    f["properties"]["tp_institution_variety"] = num(r, "institution_variety")
    f["properties"]["tp_third_places"] = r.get("third_places", "")
    f["properties"]["tp_third_per_10k"] = num(r, "third_per_10k")
    f["properties"]["tp_trust_raw"] = num(r, "trust_raw")
    f["properties"]["tp_trust"] = num(r, "trust_adj")
    f["properties"]["tp_trust_rank"] = r.get("trust_rank", "")
    f["properties"]["tp_mapping_intensity"] = num(r, "mapping_intensity")
    f["properties"]["tp_coverage_adjust"] = num(r, "coverage_adjust")
    f["properties"]["tp_count_stability"] = r.get("count_stability", "")
tp_areas_fc = tp_areas_json

bl_stats = json.load(open("out/belonging_stats.json"))
bl_rows = list(csv.DictReader(open("out/region17_belonging.csv", encoding="utf-8-sig")))
bl_by = {r["neighbourhood"]: r for r in bl_rows}
bl_areas_json = json.loads(json.dumps(areas_json))
for f in bl_areas_json["features"]:
    r = bl_by.get(f["properties"]["name"], {})
    f["properties"]["bl_anchors"] = r.get("anchors", "")
    f["properties"]["bl_anchors_per_10k"] = num(r, "anchors_per_10k")
    f["properties"]["bl_informal"] = r.get("informal", "")
    f["properties"]["bl_informal_per_10k"] = num(r, "informal_per_10k")
    f["properties"]["bl_buildings_150m"] = r.get("buildings_150m", "")
    f["properties"]["bl_buildings"] = r.get("buildings", "")
    f["properties"]["bl_daily_150m_pct"] = num(r, "daily_150m_pct")
    f["properties"]["bl_median_daily_distance_m"] = num(r, "median_daily_distance_m")
    f["properties"]["bl_named_street_pct"] = num(r, "named_street_pct")
    f["properties"]["bl_quality_index"] = num(r, "quality_index")
    f["properties"]["bl_belonging_raw"] = num(r, "belonging_raw")
    f["properties"]["bl_belonging"] = num(r, "belonging_adj")
    f["properties"]["bl_belonging_rank"] = r.get("belonging_rank", "")
    f["properties"]["bl_mapping_intensity"] = num(r, "mapping_intensity")
    f["properties"]["bl_coverage_adjust"] = num(r, "coverage_adjust")
    f["properties"]["bl_count_stability"] = r.get("count_stability", "")
bl_areas_fc = bl_areas_json

bpop_fc = json.load(open("out/region17_building_population.geojson"))
bpop_stats = json.load(open("out/region17_building_population_stats.json"))

heat_leg_html = "".join(
    f'<span><span class="sq" style="background:{c};border-color:#8c2d04"></span>{lab}</span>'
    for c, lab in zip(heat_stats["colors"], heat_stats["legend"]))
map_html = """<!DOCTYPE html>
<html lang="fa" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>نقشه داده‌های منطقه ۱۷ تهران</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<link rel="stylesheet" href="https://unpkg.com/leaflet.markercluster@1.5.3/dist/MarkerCluster.css">
<link rel="stylesheet" href="https://unpkg.com/leaflet.markercluster@1.5.3/dist/MarkerCluster.Default.css">
<style>
body{margin:0;font-family:Tahoma,sans-serif;background:#f5f6f8}
#head{padding:10px 16px;background:#1f4e78;color:#fff}
#head b{font-size:17px}
#nb{padding:3px 6px;font-family:inherit}
#bar{padding:8px 16px;background:#fff;border-bottom:1px solid #ddd;font-size:12px;max-height:132px;overflow:auto}
#bar label{display:inline-block;margin:2px 0 2px 14px;white-space:nowrap;cursor:pointer}
#bar2{padding:6px 16px;background:#fff;border-bottom:1px solid #ddd;font-size:12px;line-height:2.1}
#bar2 label{display:inline-block;margin-left:16px;white-space:nowrap;cursor:pointer}
#bar3{padding:5px 16px;background:#fff;border-bottom:1px solid #ddd;font-size:12px;line-height:2.1}
#bar3 label{display:inline-block;margin-left:16px;white-space:nowrap;cursor:pointer}
#bar4{padding:5px 16px;background:#fff;border-bottom:1px solid #ddd;font-size:12px;line-height:2.1}
#bar4 label{display:inline-block;margin-left:16px;white-space:nowrap;cursor:pointer}
#bar4 select{padding:2px 4px;font-family:inherit;font-size:12px}
#bar3 .lg{margin-right:6px;color:#444}
#bar3 .lg span{display:inline-block;margin-left:12px;white-space:nowrap}
.sq{display:inline-block;width:12px;height:12px;border:1px solid #555;margin-left:4px;vertical-align:-1px}
.ln{display:inline-block;width:14px;height:3px;margin-left:4px;vertical-align:3px}
#map{height:calc(100vh - 300px)}
.dot{display:inline-block;width:11px;height:11px;border-radius:50%;margin-left:5px}
.pop{font-size:12px;line-height:1.7}
.pop b{font-size:13px}
</style></head><body>
<div id="head"><b>داده‌های منطقه ۱۷ شهرداری تهران</b> &nbsp;|&nbsp; __N__ رکورد &nbsp;|&nbsp; منبع: OpenStreetMap<br><span style="font-size:12px">__BLCNT__ قطعهٔ ساختمان، __WALKKM__ کیلومتر مسیر پیاده و __GAPS__ نقطهٔ آدرس بدون قطعهٔ ساختمان. لایهٔ حرارتی: __HEATSV__ امکانات و خدمات در __HEATN__ سلول __CELLM__ متری. جمعیت برآوردی: __BPPOP__ نفر در __BPN__ ساختمان مسکونی؛ بقیهٔ جمعیت قطعهٔ مسکونی در OSM ندارد. برآورد فقط برای ساختمان‌های نقشه‌شده است. خطوط خاکستری مرز محله‌ها است.</span></div>
<div id="bar"></div>
<div id="bar2">
<label>محله: <select id="nb"><option value="">همه</option></select></label>
<label><input type="checkbox" id="cb-bld" checked><span class="sq" style="background:#a1887f;border-color:#4e342e"></span>قطعهٔ ساختمان</label>
<label><input type="checkbox" id="cb-walk" checked><span class="ln" style="background:#1b5e20"></span>مسیر پیاده</label>
<label><input type="checkbox" id="cb-addr" checked><span class="dot" style="background:#42a5f5"></span>نقطهٔ آدرس</label>
<label><input type="checkbox" id="cb-gap" checked><span class="dot" style="background:#e53935"></span>آدرس بدون قطعهٔ ساختمان</label>
<label><input type="checkbox" id="cb-gapnb" checked><span class="sq" style="background:#de2d26"></span>شکاف خدمات (محله)</label>
<label><input type="checkbox" id="cb-pc" checked><span class="sq" style="background:#1f78b4"></span>خدمت به ازای جمعیت (محله)</label>
</div>
<div id="bar3">
<label><input type="checkbox" id="cb-heat" checked><span class="sq" style="background:#feb24c;border-color:#b10026"></span>شدت امکانات و خدمات (سلول __CELLM__ متری)</label>
<span class="lg">__HEATLEG__</span>
</div>
<div id="bar4">
<label><input type="checkbox" id="cb-iso" checked><span class="sq" style="background:#e6550d;border-color:#8c2d04"></span>ایزوکرون پیاده (شبکهٔ معابر)</label>
<label>خدمت: <select id="iso-sv"><option>همه خدمات</option><option>مدرسه</option><option>داروخانه</option><option>پارک</option><option>نانوایی</option></select></label>
<label>دقیقه: <select id="iso-min"><option>5</option><option selected>10</option><option>15</option></select></label>
<label><input type="checkbox" id="cb-transit" checked><span class="dot" style="background:#9c27b0"></span>ایستگاه حمل‌ونقل عمومی</label>
<label><input type="checkbox" id="cb-eq" checked><span class="sq" style="background:#6a51a3"></span>اولویت عدالت دسترسی (محله)</label>
<label><input type="checkbox" id="cb-nq" checked><span class="sq" style="background:#238443"></span>سهم بن‌بست از طول معبر (محله)</label>
<label><input type="checkbox" id="cb-sat"><span class="sq" style="background:#6d4c41"></span>تصویر ماهواره‌ای</label>
<label><input type="checkbox" id="cb-green" checked><span class="sq" style="background:#31a354"></span>فضای سبز به ازای جمعیت (محله)</label>
<label><input type="checkbox" id="cb-pq" checked><span class="sq" style="background:#d95f0e"></span>کیفیت معابر (محله)</label>
<label><input type="checkbox" id="cb-bpop" checked><span class="sq" style="background:#f16913"></span>جمعیت برآوردی ساختمان‌ها</label>
<label><input type="checkbox" id="cb-ci" checked><span class="sq" style="background:#c51b8a"></span>کیفیت تجربه فرهنگی (محله)</label>
<label><input type="checkbox" id="cb-id" checked><span class="sq" style="background:#8c510a"></span>هویت محلی (محله)</label>
<label><input type="checkbox" id="cb-tp" checked><span class="sq" style="background:#756bb1"></span>اعتماد جانشین (محله)</label>
<label><input type="checkbox" id="cb-bl" checked><span class="sq" style="background:#31a354"></span>حس تعلق (محله)</label>
</div>
<div id="map"></div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script src="https://unpkg.com/leaflet.markercluster@1.5.3/dist/leaflet.markercluster.js"></script>
<script>
var DATA=__DATA__, COL=__COL__, BD=__BD__, AR=__AR__, BLD=__BLD__, WALK=__WALK__, ADDR=__ADDR__, GAPAREA=__GAPAREA__, PCAREA=__PERCAP__, ISO=__ISO__, TRANSIT=__TRANSIT__, EQAREA=__EQAREA__, NQAREA=__NQAREA__, GREENAREA=__GREENAREA__, PQAREA=__PQAREA__, CIAREA=__CIAREA__, TPAREA=__TPAREA__, BLAREA=__BLAREA__, BPOP=__BPOP__, BPOPSTAT=__BPOPSTAT__;
var map=L.map('map').setView([35.6566,51.3625],14);
var baseStreet=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}',{maxZoom:19,attribution:'نقشهٔ پایه: &copy; Esri، HERE، OpenStreetMap'}).addTo(map);
var baseSat=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',{maxZoom:19,attribution:'تصویر: &copy; Esri، Maxar، Earthstar Geographics'});
document.getElementById('cb-sat').onchange=function(e){
  if(e.target.checked){ map.removeLayer(baseStreet); baseSat.addTo(map); }
  else { map.removeLayer(baseSat); baseStreet.addTo(map); }
};
var bd=L.geoJSON(BD,{style:{color:'#c0392b',weight:3,fill:false,dashArray:'6 4'}}).addTo(map);
map.fitBounds(bd.getBounds());
L.geoJSON(AR,{interactive:false,style:{color:'#2c3e50',weight:1.2,fillOpacity:0.05}}).addTo(map);
var areaLabels=L.layerGroup().addTo(map);
L.geoJSON(AR,{style:{color:'#2c3e50',weight:1.2,fillOpacity:0},onEachFeature:function(f,l){
  var p=f.properties;
  l.bindTooltip('<b>'+p.name+'</b> ('+p.level+')'+(p.walk_km?'<br>مسیر پیاده: '+p.walk_km+' کیلومتر':''),{sticky:true});
}}).addTo(areaLabels);
/* ---- service heat grid (cells of __CELLM__ m) */
var HEAT=__HEAT__, HB=__HB__, HC=__HC__, CELLM=__CELLM__;
map.createPane('heatPane'); map.getPane('heatPane').style.zIndex=350;
function heatColor(n){for(var i=0;i<HB.length;i++){if(n<=HB[i])return HC[i];}return HC[HC.length-1];}
var LAY={heat:true,bld:true,walk:true,addr:true,gap:true,gapnb:true,pc:true,transit:true,eq:true,nq:true,iso:true,green:true,pq:true,ci:true,id:true,tp:true,bl:true,bpop:true};
var heatG=L.layerGroup().addTo(map), bldG=L.layerGroup().addTo(map), walkG=L.layerGroup().addTo(map),
    addrG=L.layerGroup().addTo(map), gapG=L.layerGroup().addTo(map), gapAreaG=L.layerGroup().addTo(map), pcAreaG=L.layerGroup().addTo(map),
    transitG=L.layerGroup().addTo(map), eqAreaG=L.layerGroup().addTo(map), nqAreaG=L.layerGroup().addTo(map),
    greenAreaG=L.layerGroup().addTo(map), pqAreaG=L.layerGroup().addTo(map), ciAreaG=L.layerGroup().addTo(map),
    idAreaG=L.layerGroup().addTo(map), tpAreaG=L.layerGroup().addTo(map), blAreaG=L.layerGroup().addTo(map), bpopG=L.layerGroup().addTo(map);
var heatAll=[], bldAll=[], walkAll=[], addrAll=[], gapAll=[], gapAreaAll=[], pcAreaAll=[], transitAll=[], eqAreaAll=[], nqAreaAll=[], greenAreaAll=[], pqAreaAll=[], ciAreaAll=[], idAreaAll=[], tpAreaAll=[], blAreaAll=[], bpopAll=[];
/* ---- pedestrian isochrones (5/10/15 min), one service at a time ---- */
var isoG=L.layerGroup().addTo(map), isoService='همه خدمات', isoMin=10;
function drawIso(){
  isoG.clearLayers();
  ISO.features.forEach(function(f){
    var p=f.properties;
    if(p.service!==isoService || p.minutes!==isoMin) return;
    L.geoJSON(f,{style:{color:'#8c2d04',weight:2,fillColor:'#e6550d',fillOpacity:.22},onEachFeature:function(f2,l){
      l.bindPopup('<div class="pop"><b>ایزوکرون '+p.minutes+' دقیقه — '+p.service+'</b><br>مساحت: '+p.area_km2+' کیلومترمربع'+
        '<br>شعاع پیاده‌روی: '+p.reach_m+' متر (سرعت '+p.walk_speed_m_per_min+' متر در دقیقه)'+
        '<br>مبدأ: '+p.sources+' نقطه<br>یال استفاده‌شده: '+p.network_edges_used+'</div>');
      l.bindTooltip('ایزوکرون '+p.minutes+' دقیقه — '+p.service,{sticky:true});
    }}).addTo(isoG);
  });
}
drawIso();
document.getElementById('iso-sv').onchange=function(e){isoService=e.target.value;drawIso();};
document.getElementById('iso-min').onchange=function(e){isoMin=+e.target.value;drawIso();};
L.geoJSON(HEAT,{pane:'heatPane',style:function(f){return {color:'#662506',weight:.4,
    fillColor:heatColor(f.properties.per_km2),fillOpacity:.68};},onEachFeature:function(f,l){
  var p=f.properties;
  l.bindPopup('<div class="pop"><b>سلول '+CELLM+' متری</b><br>'+p.service_pois+' امکانات و خدمات'+
    '<br>تراکم: '+p.per_km2+' در کیلومترمربع'+(p.top_group?'<br>بیشترین گروه: '+p.top_group:'')+
    (p.neighbourhood?'<br>محله: '+p.neighbourhood:'')+'<br>مساحت سلول: '+p.area_km2+' کیلومترمربع</div>');
  l.bindTooltip(p.service_pois+' خدمت — '+p.per_km2+' در کیلومترمربع',{sticky:true});
  l._nb=p.neighbourhood||''; heatAll.push(l);
}});
/* ---- service gap by neighbourhood ---- */
function gapColor(n){var bins=[5,10,15,20,30,40],cols=["#fee5d9","#fcbba1","#fc9272","#fb6a4a","#de2d26","#a50f15"];for(var i=0;i<bins.length;i++){if(n<=bins[i])return cols[i];}return cols[cols.length-1];}
L.geoJSON(GAPAREA,{style:function(f){return {color:'#7f0000',weight:1.5,fillColor:gapColor(f.properties.gap_score||0),fillOpacity:.42};},onEachFeature:function(f,l){
  var p=f.properties;
  l.bindPopup('<div class="pop"><b>'+p.name+'</b><br>نمرهٔ شکاف: '+p.gap_score+'<br>خدمت در کیلومترمربع: '+p.gap_service_per_km2+'<br>تعداد خدمت: '+p.gap_service_pois+'<br>پوشش همهٔ خدمات در ۴۰۰ متر: '+p.gap_any_pct_400+'٪<br>شکاف‌ها: '+(p.gap_zero_types||'-')+'</div>');
  l.bindTooltip(p.name+' — نمرهٔ شکاف '+p.gap_score,{sticky:true});
  l._nb=p.name||''; gapAreaAll.push(l);
}});
/* ---- per-capita service density by neighbourhood ---- */
function pcColor(n){var bins=[2,3,4,5,6,8],cols=["#f7fbff","#deebf7","#c6dbef","#9ecae1","#6baed6","#3182bd"];for(var i=0;i<bins.length;i++){if(n<=bins[i])return cols[i];}return cols[cols.length-1];}
L.geoJSON(PCAREA,{style:function(f){return {color:'#08519c',weight:1.5,fillColor:pcColor(f.properties.pc_service_per_1000||0),fillOpacity:.42};},onEachFeature:function(f,l){
  var p=f.properties;
  l.bindPopup('<div class="pop"><b>'+p.name+'</b><br>جمعیت: '+p.pc_population+'<br>خدمت: '+p.pc_service_pois+'<br>خدمت به ازای ۱۰۰۰ نفر: '+p.pc_service_per_1000+'<br>مدرسه/۱۰۰۰: '+p.pc_school_per_1000+'<br>داروخانه/۱۰۰۰: '+p.pc_pharmacy_per_1000+'<br>پارک/۱۰۰۰: '+p.pc_park_per_1000+'<br>نانوایی/۱۰۰۰: '+p.pc_bakery_per_1000+'</div>');
  l.bindTooltip(p.name+' — '+p.pc_service_per_1000+' خدمت به ازای ۱۰۰۰ نفر',{sticky:true});
  l._nb=p.name||''; pcAreaAll.push(l);
}});
/* ---- equity priority by neighbourhood ---- */
function eqColor(n){var bins=[10,15,20,25,30],cols=["#f2f0f7","#dadaeb","#bcbddc","#9e9ac8","#807dba","#6a51a3"];for(var i=0;i<bins.length;i++){if(n<=bins[i])return cols[i];}return cols[cols.length-1];}
L.geoJSON(EQAREA,{style:function(f){return {color:'#54278f',weight:1.5,fillColor:eqColor(f.properties.eq_priority||0),fillOpacity:.45};},onEachFeature:function(f,l){
  var p=f.properties;
  l.bindPopup('<div class="pop"><b>'+p.name+'</b><br>اولویت عدالت: '+p.eq_priority+'<br>کمبود پوشش: '+p.eq_deficit+
    '<br>پوشش ۵ دقیقه (ایزوکرون): '+p.eq_coverage_5min+'٪<br>جمعیت: '+p.eq_population+
    '<br>خدمت به ازای ۱۰۰۰ نفر: '+p.eq_service_per_1000+'<br>خدمت لازم برای رسیدن به میانه: '+p.eq_services_to_median+'</div>');
  l.bindTooltip(p.name+' — اولویت عدالت '+p.eq_priority,{sticky:true});
  l._nb=p.name||''; eqAreaAll.push(l);
}});
/* ---- network quality: dead-end share by neighbourhood ---- */
function nqColor(n){var bins=[5,10,15,20],cols=["#ffffcc","#c2e699","#78c679","#238443","#004529"];for(var i=0;i<bins.length;i++){if(n<=bins[i])return cols[i];}return cols[cols.length-1];}
L.geoJSON(NQAREA,{style:function(f){return {color:'#004529',weight:1.5,fillColor:nqColor(f.properties.nq_dead_pct||0),fillOpacity:.45};},onEachFeature:function(f,l){
  var p=f.properties;
  l.bindPopup('<div class="pop"><b>'+p.name+'</b><br>سهم بن‌بست از طول معبر: '+p.nq_dead_pct+'٪'+
    '<br>بن‌بست در کیلومترمربع: '+p.nq_dead_per_km2+'<br>گره‌ها: '+p.nq_nodes+
    '<br>قطعهٔ بی‌نام: '+p.nq_unnamed_pct+'٪<br>میانگین درجه: '+p.nq_mean_degree+'</div>');
  l.bindTooltip(p.name+' — بن‌بست '+p.nq_dead_pct+'٪ از طول',{sticky:true});
  l._nb=p.name||''; nqAreaAll.push(l);
}});
/* ---- green space per person by neighbourhood ---- */
function greenColor(n){var bins=[1,2,4,6,8],cols=["#edf8e9","#c7e9c0","#a1d99b","#74c476","#31a354","#006d2c"];for(var i=0;i<bins.length;i++){if(n<=bins[i])return cols[i];}return cols[cols.length-1];}
L.geoJSON(GREENAREA,{style:function(f){return {color:'#00441b',weight:1.5,fillColor:greenColor(f.properties.gr_m2_per_person||0),fillOpacity:.45};},onEachFeature:function(f,l){
  var p=f.properties;
  l.bindPopup('<div class="pop"><b>'+p.name+'</b><br>فضای سبز به ازای هر نفر: '+p.gr_m2_per_person+' مترمربع'+
    '<br>جمعیت: '+p.gr_population+'<br>مساحت فضای سبز: '+p.gr_area_ha+' هکتار<br>تعداد قطعه: '+p.gr_sites+
    '<br>قطعه به ازای ۱۰۰۰ نفر: '+p.gr_sites_per_1000+'</div>');
  l.bindTooltip(p.name+' — '+p.gr_m2_per_person+' مترمربع فضای سبز برای هر نفر',{sticky:true});
  l._nb=p.name||''; greenAreaAll.push(l);
}});
/* ---- passage quality index by neighbourhood ---- */
function pqColor(n){var bins=[4,8,12,16,20,24],cols=["#ffffd4","#fed98e","#fe9929","#ec7014","#cc4c02","#993404","#662506"];for(var i=0;i<bins.length;i++){if(n<=bins[i])return cols[i];}return cols[cols.length-1];}
L.geoJSON(PQAREA,{style:function(f){return {color:'#662506',weight:1.5,fillColor:pqColor(f.properties.pq_quality||0),fillOpacity:.6};},onEachFeature:function(f,l){
  var p=f.properties;
  l.bindPopup('<div class="pop"><b>'+p.name+'</b><br>شاخص کیفیت معابر: '+p.pq_quality+' از ۱۰۰'+
    '<br>آسفالت: '+p.pq_asphalt_pct+'٪<br>روشنایی: '+p.pq_lit_pct+'٪<br>پیاده‌رو: '+p.pq_sidewalk_pct+'٪'+
    '<br>عرض ثبت‌شده: '+p.pq_width_pct+'٪<br>روسازی ثبت‌شده: '+p.pq_tagged_pct+'٪'+
    '<br>نام‌گذاری: '+p.pq_named_pct+'٪<br>طول معبر: '+p.pq_street_km+' کیلومتر<br>قطعه: '+p.pq_segments+'</div>');
  l.bindTooltip(p.name+' — کیفیت معابر '+p.pq_quality,{sticky:true});
  l._nb=p.name||''; pqAreaAll.push(l);
}});
/* ---- culture experience quality by neighbourhood ---- */
function ciColor(n){var bins=[20,40,60,80],cols=["#fde0dd","#fa9fb5","#f768a1","#c51b8a","#7a0177"];for(var i=0;i<bins.length;i++){if(n<=bins[i])return cols[i];}return cols[cols.length-1];}
L.geoJSON(CIAREA,{style:function(f){return {color:'#49006a',weight:1.5,fillColor:ciColor(f.properties.ci_culture||0),fillOpacity:.55};},onEachFeature:function(f,l){
  var p=f.properties;
  l.bindPopup('<div class="pop"><b>'+p.name+'</b><br>کیفیت تجربه فرهنگی: '+p.ci_culture+' از ۱۰۰ (رتبه '+p.ci_culture_rank+')'+
    '<br>مکان فرهنگی: '+p.ci_culture_places+'<br>مکان فرهنگی به ازای ۱۰ هزار نفر: '+p.ci_culture_per_10k+
    '<br>فضای شخص سوم: '+p.ci_third+'<br>تنوع انواع: '+p.ci_culture_variety+
    '<br>دسترسی ۵۰۰ متری (ساختمان): '+p.ci_access_500m+'٪<br>میانهٔ فاصله تا مکان فرهنگی: '+p.ci_median_distance_m+' متر'+
    '<br>نمرهٔ خام: '+p.ci_culture_raw+'<br>ضریب تصحیح پوشش: '+p.ci_coverage_adjust+'</div>');
  l.bindTooltip(p.name+' — کیفیت تجربه فرهنگی '+p.ci_culture,{sticky:true});
  l._nb=p.name||''; ciAreaAll.push(l);
}});
/* ---- local identity by neighbourhood ---- */
function idColor(n){var bins=[20,40,60,80],cols=["#f6e8c3","#dfc27d","#bf812d","#8c510a","#543005"];for(var i=0;i<bins.length;i++){if(n<=bins[i])return cols[i];}return cols[cols.length-1];}
L.geoJSON(CIAREA,{style:function(f){return {color:'#3f1f00',weight:1.5,fillColor:idColor(f.properties.ci_identity||0),fillOpacity:.55};},onEachFeature:function(f,l){
  var p=f.properties;
  l.bindPopup('<div class="pop"><b>'+p.name+'</b><br>هویت محلی: '+p.ci_identity+' از ۱۰۰ (رتبه '+p.ci_identity_rank+')'+
    '<br>نشانهٔ تاریخی: '+p.ci_heritage+'<br>نشانهٔ تاریخی در کیلومترمربع: '+p.ci_heritage_per_km2+
    '<br>لنگر محله: '+p.ci_anchors+'<br>لنگر به ازای ۱۰ هزار نفر: '+p.ci_anchors_per_10k+
    '<br>معابر نام‌دار: '+p.ci_named_street_pct+'٪<br>نقاط نام‌دار: '+p.ci_named_poi_pct+'٪'+
    '<br>نمرهٔ خام: '+p.ci_identity_raw+'<br>ضریب تصحیح پوشش: '+p.ci_coverage_adjust+'</div>');
  l.bindTooltip(p.name+' — هویت محلی '+p.ci_identity,{sticky:true});
  l._nb=p.name||''; idAreaAll.push(l);
}});
/* ---- trust proxy by neighbourhood ---- */
function tpColor(n){var bins=[20,40,60,80],cols=["#f2f0f7","#cbc9e2","#9e9ac8","#756bb1","#54278f"];for(var i=0;i<bins.length;i++){if(n<=bins[i])return cols[i];}return cols[cols.length-1];}
L.geoJSON(TPAREA,{style:function(f){return {color:'#3f007d',weight:1.5,fillColor:tpColor(f.properties.tp_trust||0),fillOpacity:.55,dashArray:'4 3'};},onEachFeature:function(f,l){
  var p=f.properties;
  l.bindPopup('<div class="pop"><b>'+p.name+'</b><br>اعتماد (جانشین): '+p.tp_trust+' از ۱۰۰ (رتبه '+p.tp_trust_rank+')'+
    '<br><i>این عدد اعتماد را اندازه نمی‌گیرد؛ فقط چگالی نهادها و فضاهای شخص سوم را نشان می‌دهد.</i>'+
    '<br>نهاد محلی: '+p.tp_institutions+'<br>نهاد به ازای ۱۰ هزار نفر: '+p.tp_inst_per_10k+
    '<br>انواع نهاد: '+p.tp_institution_types+'<br>فضای شخص سوم: '+p.tp_third_places+'<br>فضای شخص سوم به ازای ۱۰ هزار نفر: '+p.tp_third_per_10k+
    '<br>نمرهٔ خام: '+p.tp_trust_raw+'<br>ضریب تصحیح پوشش: '+p.tp_coverage_adjust+'<br>پایداری شمار: '+p.tp_count_stability+'</div>');
  l.bindTooltip(p.name+' — اعتماد (جانشین) '+p.tp_trust,{sticky:true});
  l._nb=p.name||''; tpAreaAll.push(l);
}});
/* ---- sense of belonging by neighbourhood ---- */
function blColor(n){var bins=[20,40,60,80],cols=["#e5f5e0","#a1d99b","#74c476","#31a354","#006d2c"];for(var i=0;i<bins.length;i++){if(n<=bins[i])return cols[i];}return cols[cols.length-1];}
L.geoJSON(BLAREA,{style:function(f){return {color:'#00441b',weight:1.5,fillColor:blColor(f.properties.bl_belonging||0),fillOpacity:.55};},onEachFeature:function(f,l){
  var p=f.properties;
  l.bindPopup('<div class="pop"><b>'+p.name+'</b><br>حس تعلق: '+p.bl_belonging+' از ۱۰۰ (رتبه '+p.bl_belonging_rank+')'+
    '<br>لنگر محله: '+p.bl_anchors+'<br>لنگر به ازای ۱۰ هزار نفر: '+p.bl_anchors_per_10k+
    '<br>مکان غیررسمی: '+p.bl_informal+'<br>مکان غیررسمی به ازای ۱۰ هزار نفر: '+p.bl_informal_per_10k+
    '<br>ساختمان با نیاز روزانه در ۱۵۰ متر: '+p.bl_daily_150m_pct+'٪<br>میانهٔ فاصلهٔ نیاز روزانه: '+p.bl_median_daily_distance_m+' متر'+
    '<br>معابر نام‌دار: '+p.bl_named_street_pct+'٪<br>شاخص کیفیت معابر: '+p.bl_quality_index+
    '<br>نمرهٔ خام: '+p.bl_belonging_raw+'<br>ضریب تصحیح پوشش: '+p.bl_coverage_adjust+'<br>پایداری شمار: '+p.bl_count_stability+'</div>');
  l.bindTooltip(p.name+' — حس تعلق '+p.bl_belonging,{sticky:true});
  l._nb=p.name||''; blAreaAll.push(l);
}});
/* ---- estimated building population ---- */
function bpopColor(n){var bins=[5,15,40,100,250],cols=["#ffffb2","#fed976","#feb24c","#fd8d3c","#f16913","#a63603"];for(var i=0;i<bins.length;i++){if(n<=bins[i])return cols[i];}return cols[cols.length-1];}
L.geoJSON(BPOP,{style:function(f){return {color:'#7f2704',weight:1,fillColor:bpopColor(f.properties.population_estimate||0),fillOpacity:.8};},onEachFeature:function(f,l){
  var p=f.properties;
  l.bindPopup('<div class="pop"><b>'+(p.name||'ساختمان')+'</b><br>جمعیت برآوردی: '+Math.round(p.population_estimate)+' نفر'+
    '<br>دسته: '+p.band+'<br>کاربری: '+p.residential_type+' (برچسب: '+p.building_tag+')'+
    (p.use_tags?'<br>برچسب مکمل: '+p.use_tags:'')+
    '<br>مساحت قطعه: '+p.area_m2+' مترمربع'+(p.levels?'<br>طبقات: '+p.levels:'')+
    '<br>سطح زیربنا: '+p.floor_area+' مترمربع'+(p.cap_applied==='بله'?'<br><b>سقف ظرفیت اعمال شد</b>':'')+
    (p.neighbourhood?'<br>محله: '+p.neighbourhood:'')+'<br>'+p.osm_id+'</div>');
  l.bindTooltip((p.name||'ساختمان')+' — برآورد '+Math.round(p.population_estimate)+' نفر',{sticky:true});
  l._nb=p.neighbourhood||''; bpopAll.push(l);
}});
/* ---- public transport stops ---- */
TRANSIT.features.forEach(function(f){
  var p=f.properties, ll=[f.geometry.coordinates[1],f.geometry.coordinates[0]];
  var m=L.circleMarker(ll,{radius:5,color:'#4a148c',weight:1.5,fillColor:'#9c27b0',fillOpacity:.95});
  m.bindPopup('<div class="pop"><b>'+(p.name||'(بدون نام)')+'</b><br>نوع: '+p.kind+
    (p.ref?'<br>کد خط: '+p.ref:'')+(p.shelter?'<br>سرپوشیده: '+p.shelter:'')+
    (p.neighbourhood?'<br>محله: '+p.neighbourhood:'')+'<br>'+p.osm_id+'</div>');
  m.bindTooltip((p.name||p.kind),{sticky:true});
  m._nb=p.neighbourhood||''; transitAll.push(m);
});
/* ---- building footprints */
L.geoJSON(BLD,{style:{color:'#4e342e',weight:1.2,fillColor:'#a1887f',fillOpacity:.7},onEachFeature:function(f,l){
  var p=f.properties, a=[p['addr:street'],p['addr:housenumber']].filter(Boolean).join('، ');
  l.bindPopup('<div class="pop"><b>'+(p.name||'ساختمان')+'</b><br>مساحت: '+p.area_m2+' مترمربع'+
    (p.building?'<br>نوع: '+p.building:'')+(p.levels?'<br>طبقات: '+p.levels:'')+
    (a?'<br>نشانی: '+a:'')+(p.neighbourhood?'<br>محله: '+p.neighbourhood:'')+'<br>'+p.osm_id+'</div>');
  l._nb=p.neighbourhood||''; bldAll.push(l);
}});
/* ---- pedestrian network */
L.geoJSON(WALK,{style:{color:'#1b5e20',weight:2.5,opacity:1},onEachFeature:function(f,l){
  var p=f.properties;
  l.bindPopup('<div class="pop"><b>'+(p.name||'(بدون نام)')+'</b><br>'+p.highway+'<br>طول: '+p.length_m+' متر'+
    (p.surface?'<br>روسازی: '+p.surface:'')+(p.neighbourhood?'<br>محله: '+p.neighbourhood:'')+'<br>'+p.osm_id+'</div>');
  l.bindTooltip((p.name||p.highway)+' — '+p.length_m+' متر',{sticky:true});
  l._nb=p.neighbourhood||''; walkAll.push(l);
}});
/* ---- address points, split by building coverage */
ADDR.features.forEach(function(f){
  var p=f.properties, ll=[f.geometry.coordinates[1],f.geometry.coordinates[0]];
  var m=L.circleMarker(ll,{radius:p.has_building?3.5:5,color:p.has_building?'#0d47a1':'#b71c1c',weight:1,
    fillColor:p.has_building?'#42a5f5':'#e53935',fillOpacity:.9});
  m.bindPopup('<div class="pop"><b>پلاک '+(p.housenumber||'—')+'</b><br>'+(p.street||'(بدون خیابان)')+
    (p.neighbourhood?'<br>محله: '+p.neighbourhood:'')+'<br>فاصله تا نزدیک‌ترین قطعهٔ ساختمان: '+p.nearest_building_m+' متر'+
    (p.has_building?'':'<br><b style="color:#b71c1c">بدون قطعهٔ ساختمان</b>')+'<br>'+p.osm_id+'</div>');
  m._nb=p.neighbourhood||'';
  (p.has_building?addrAll:gapAll).push(m);
});
var cluster=L.markerClusterGroup({chunkedLoading:true,maxClusterRadius:48});
map.addLayer(cluster);
var markers={}, active={};
var bar=document.getElementById('bar');
Object.keys(COL).forEach(function(g){
  active[g]=true;
  var l=document.createElement('label');
  l.innerHTML='<input type="checkbox" checked data-g="'+g+'"><span class="dot" style="background:'+COL[g]+'"></span>'+g;
  l.querySelector('input').onchange=function(e){active[g]=e.target.checked;draw();};
  bar.appendChild(l);
});
var nbSel=document.getElementById('nb'), nbActive='';
var seen={};
DATA.forEach(function(d,i){
  var m=L.circleMarker([d[0],d[1]],{radius:4,color:COL[d[4]],weight:1,fillColor:COL[d[4]],fillOpacity:.85});
  m.bindPopup('<div class="pop"><b>'+(d[2]||'(بدون نام)')+'</b><br>'+d[3]+' — '+d[4]+
    (d[8]?'<br>محله: '+d[8]:'')+(d[5]?'<br>تلفن: '+d[5]:'')+(d[6]?'<br>وبگاه: '+d[6]:'')+
    '<br>'+d[7]+'</div>');
  markers[i]=m; m._g=d[4]; m._nb=d[8];
  if(d[8] && !seen[d[8]]){ seen[d[8]]=1;
    var o=document.createElement('option'); o.value=d[8]; o.textContent=d[8]; nbSel.appendChild(o); }
});
nbSel.onchange=function(e){ nbActive=e.target.value; draw(); };
function draw(){
  cluster.clearLayers();
  for(var i in markers){ var m=markers[i];
    if(active[m._g] && (!nbActive || m._nb===nbActive)) cluster.addLayer(m); }
  [[heatG,heatAll,'heat'],[bldG,bldAll,'bld'],[walkG,walkAll,'walk'],[addrG,addrAll,'addr'],[gapG,gapAll,'gap'],[gapAreaG,gapAreaAll,'gapnb'],[pcAreaG,pcAreaAll,'pc'],[transitG,transitAll,'transit'],[eqAreaG,eqAreaAll,'eq'],[nqAreaG,nqAreaAll,'nq'],[greenAreaG,greenAreaAll,'green'],[pqAreaG,pqAreaAll,'pq'],[ciAreaG,ciAreaAll,'ci'],[idAreaG,idAreaAll,'id'],[tpAreaG,tpAreaAll,'tp'],[blAreaG,blAreaAll,'bl'],[bpopG,bpopAll,'bpop']].forEach(function(t){
    t[0].clearLayers();
    if(!LAY[t[2]]) return;
    t[1].forEach(function(l){ if(!nbActive || l._nb===nbActive) t[0].addLayer(l); });
  });
}
['heat','bld','walk','addr','gap','gapnb','pc','transit','eq','nq','iso','green','pq','ci','id','tp','bl','bpop'].forEach(function(k){
  var cb=document.getElementById('cb-'+k);
  cb.onchange=function(e){ LAY[k]=e.target.checked;
    if(k==='iso'){ if(e.target.checked){map.addLayer(isoG);}else{map.removeLayer(isoG);} return; }
    draw(); };
});
draw();
</script></body></html>"""
map_html = (map_html.replace("__DATA__", json.dumps(pts, ensure_ascii=False))
            .replace("__COL__", json.dumps(cmap, ensure_ascii=False))
            .replace("__BD__", json.dumps(boundary, ensure_ascii=False))
            .replace("__AR__", json.dumps(areas_fc, ensure_ascii=False))
            .replace("__BLD__", json.dumps(bld_fc, ensure_ascii=False))
            .replace("__WALK__", json.dumps(walk_fc, ensure_ascii=False))
            .replace("__ADDR__", json.dumps(addr_fc, ensure_ascii=False))
            .replace("__HEAT__", json.dumps(heat_fc, ensure_ascii=False))
            .replace("__HB__", json.dumps(heat_stats["bins"]))
            .replace("__HC__", json.dumps(heat_stats["colors"]))
            .replace("__CELLM__", str(int(heat_stats["cell_size_m"])))
            .replace("__HEATSV__", format(heat_stats["service_pois"], ","))
            .replace("__HEATN__", format(heat_stats["cells_with_service"], ","))
            .replace("__N__", format(len(pts), ","))
            .replace("__BLCNT__", format(walk_stats["buildings"], ","))
            .replace("__WALKKM__", format(walk_stats["walk_km"], ","))
            .replace("__GAPS__", format(walk_stats["addresses_without_building"], ","))
            .replace("__GAPAREA__", json.dumps(gap_areas_fc, ensure_ascii=False))
            .replace("__PERCAP__", json.dumps(pc_areas_fc, ensure_ascii=False))
            .replace("__HEATLEG__", "تراکم خدمت (در کیلومترمربع): " + heat_leg_html)
            .replace("__ISO__", json.dumps(iso_fc, ensure_ascii=False))
            .replace("__TRANSIT__", json.dumps(transit_fc, ensure_ascii=False))
            .replace("__EQAREA__", json.dumps(eq_areas_fc, ensure_ascii=False))
            .replace("__NQAREA__", json.dumps(nq_areas_fc, ensure_ascii=False))
            .replace("__GREENAREA__", json.dumps(gr_areas_fc, ensure_ascii=False))
            .replace("__PQAREA__", json.dumps(pq_areas_fc, ensure_ascii=False))
            .replace("__CIAREA__", json.dumps(ci_areas_fc, ensure_ascii=False))
            .replace("__TPAREA__", json.dumps(tp_areas_fc, ensure_ascii=False))
            .replace("__BLAREA__", json.dumps(bl_areas_fc, ensure_ascii=False))
            .replace("__BPOP__", json.dumps(bpop_fc, ensure_ascii=False))
            .replace("__BPOPSTAT__", json.dumps({"buildings": bpop_stats.get("buildings"),
                                                   "mean": bpop_stats.get("mean_population_per_building")}, ensure_ascii=False))
            .replace("__BPPOP__", format(bpop_stats.get("population_covered") or 0, ","))
            .replace("__BPN__", format(bpop_stats.get("buildings") or 0, ",")))
open("out/region17_map.html", "w", encoding="utf-8").write(map_html)

# ---------------------------------------------------------------- report
def bar_css(n, mx):
    return f'<div style="background:#1f4e78;height:14px;width:{max(2, round(n / mx * 100))}%;border-radius:3px"></div>'

gmax = max(stats["groups"].values())
grows = "".join(f"<tr><td>{html.escape(g)}</td><td>{n:,}</td><td style='width:42%'>{bar_css(n, gmax)}</td></tr>"
                for g, n in stats["groups"].items())
cmax = stats["cats"][0]["n"]
crows = "".join(f"<tr><td>{html.escape(c['group'])}</td><td>{html.escape(c['cat'])}</td><td>{c['n']:,}</td>"
                f"<td style='width:32%'>{bar_css(c['n'], cmax)}</td></tr>" for c in stats["cats"][:40])
area_rows = sorted(stats["areas"], key=lambda a: (a["level"] != "10", -a["total"]))
amax = max(a["total"] for a in area_rows) or 1
arows = "".join(f"<tr><td>{html.escape(a['name'])}</td><td>{a['level']}</td><td>{a['total']:,}</td>"
                f"<td>{a['per_km2']:g}</td>"
                f"<td style='width:28%'>{bar_css(a['total'], amax)}</td></tr>"
                for a in area_rows)
            
kmax = max(v for _, v in stats["street_classes"]) or 1
krows = "".join(f"<tr><td>{html.escape(k)}</td><td>{v:,}</td>"
                f"<td style='width:28%'>{bar_css(v, kmax)}</td></tr>"
                for k, v in stats["street_classes"][:12])

nstr = len(streets) or 1
attr_rows = "".join(
    f"<tr><td>{k}</td><td>{v:,}</td><td>{round(100 * v / nstr, 1)}٪</td></tr>"
    for k, v in (("روسازی", stats["street_attr"]["surface"]),
                 ("تعداد خط", stats["street_attr"]["lanes"]),
                 ("سرعت مجاز", stats["street_attr"]["maxspeed"]),
                 ("یک‌طرفه", stats["street_attr"]["oneway"]),
                 ("پل", stats["street_attr"]["bridge"]),
                 ("تونل", stats["street_attr"]["tunnel"])))

access_rows = "".join(
    f"<tr><td>{html.escape(r['area'])}</td><td>{r['level']}</td>"
    f"<td>{r['school_count']}</td><td>{r['school_pct_400']}</td>"
    f"<td>{r['pharmacy_count']}</td><td>{r['pharmacy_pct_400']}</td>"
    f"<td>{r['park_count']}</td><td>{r['park_pct_400']}</td>"
    f"<td>{r['bakery_count']}</td><td>{r['bakery_pct_400']}</td></tr>"
    for r in sorted(access["rows"], key=lambda r: (r["level"] != "10", r["any_pct_400"])))
smax = stats["top_streets"][0][1] if stats["top_streets"] else 1
srows = "".join(f"<tr><td>{i}</td><td>{html.escape(n)}</td><td>{round(l/1000, 2)}</td>"
                f"<td style='width:32%'>{bar_css(l, smax)}</td></tr>"
                for i, (n, l) in enumerate(stats["top_streets"], 1))

pqd = pq_stats["district"]
pqdr = pq_stats["by_class"]["drivable"]
pqpe = pq_stats["by_class"]["pedestrian"]
pqrows = "".join(
    f"<tr><td>{html.escape(r['neighbourhood'])}</td><td>{r['street_km']}</td>"
    f"<td>{r['asphalt_pct']}</td><td>{r['tagged_surface_pct']}</td><td>{r['lit_pct']}</td>"
    f"<td>{r['sidewalk_pct']}</td><td>{r['width_pct']}</td><td>{r['named_pct']}</td>"
    f"<td><b>{r['quality_index']}</b></td>"
    f"<td style='width:20%'>{bar_css(r['quality_index'], 30)}</td></tr>"
    for r in pq_stats["neighbourhoods"])
pq_best = max(pq_stats["neighbourhoods"], key=lambda r: r["quality_index"])
pq_worst = min(pq_stats["neighbourhoods"], key=lambda r: r["quality_index"])

ci_d = ci_stats["district"]
tp_d = tp_stats["district"]
bl_d = bl_stats["district"]
ci_tr = "".join(
    f"<tr><td>{html.escape(r['neighbourhood'])}</td><td>{r['culture']}</td><td>{r['culture_per_10k']}</td>"
    f"<td>{r['access_500m_pct']}</td><td>{r['median_distance_m']}</td><td>{r['third']}</td>"
    f"<td>{r['culture_raw']}</td><td><b>{r['culture_adj']}</b></td><td>{r['culture_rank']}</td>"
    f"<td style='width:18%'>{bar_css(r['culture_adj'], 100)}</td></tr>"
    for r in sorted(ci_stats["neighbourhoods"], key=lambda r: r["culture_rank"]))
id_tr = "".join(
    f"<tr><td>{html.escape(r['neighbourhood'])}</td><td>{r['heritage']}</td><td>{r['heritage_per_km2']}</td>"
    f"<td>{r['anchors']}</td><td>{r['anchors_per_10k']}</td><td>{r['named_street_pct']}</td>"
    f"<td>{r['named_poi_pct']}</td><td>{r['identity_raw']}</td><td><b>{r['identity_adj']}</b></td><td>{r['identity_rank']}</td>"
    f"<td style='width:18%'>{bar_css(r['identity_adj'], 100)}</td></tr>"
    for r in sorted(ci_stats["neighbourhoods"], key=lambda r: r["identity_rank"]))
tp_tr = "".join(
    f"<tr><td>{html.escape(r['neighbourhood'])}</td><td>{r['institutions']}</td><td>{r['inst_per_10k']}</td>"
    f"<td>{r['institution_types']}</td><td>{r['third_places']}</td><td>{r['third_per_10k']}</td>"
    f"<td>{r['trust_raw']}</td><td><b>{r['trust_adj']}</b></td><td>{r['trust_rank']}</td>"
    f"<td>{html.escape(r['count_stability'])}</td><td style='width:18%'>{bar_css(r['trust_adj'], 100)}</td></tr>"
    for r in sorted(tp_stats["neighbourhoods"], key=lambda r: r["trust_rank"]))
bl_tr = "".join(
    f"<tr><td>{html.escape(r['neighbourhood'])}</td><td>{r['anchors']}</td><td>{r['anchors_per_10k']}</td>"
    f"<td>{r['informal']}</td><td>{r['informal_per_10k']}</td><td>{r['daily_150m_pct']}</td>"
    f"<td>{r['median_daily_distance_m']}</td><td>{r['named_street_pct']}</td>"
    f"<td>{r['belonging_raw']}</td><td><b>{r['belonging_adj']}</b></td><td>{r['belonging_rank']}</td>"
    f"<td>{html.escape(r['count_stability'])}</td><td style='width:18%'>{bar_css(r['belonging_adj'], 100)}</td></tr>"
    for r in sorted(bl_stats["neighbourhoods"], key=lambda r: r["belonging_rank"]))
ci_best = "، ".join(b["neighbourhood"] for b in ci_stats["culture"]["best"])
ci_best_s = ci_stats["culture"]["best"][0]["score"]
ci_worst = "، ".join(b["neighbourhood"] for b in ci_stats["culture"]["worst"])
ci_worst_s = ci_stats["culture"]["worst"][0]["score"]
id_best = ci_stats["identity"]["best"][0]
id_worst = ci_stats["identity"]["worst"][0]
tp_best = tp_stats["best"][0]
tp_worst = tp_stats["worst"][0]
bl_best = bl_stats["best"][0]
bl_worst = bl_stats["worst"][0]

report = f"""<!DOCTYPE html><html lang="fa" dir="rtl"><head><meta charset="utf-8">
<title>گزارش داده‌های منطقه ۱۷ تهران</title>
<style>
body{{font-family:Tahoma,sans-serif;max-width:1000px;margin:0 auto;padding:24px;line-height:1.9;color:#222}}
h1{{color:#1f4e78;border-bottom:3px solid #1f4e78;padding-bottom:8px}}
h2{{color:#1f4e78;margin-top:32px}}
table{{width:100%;border-collapse:collapse;font-size:13px;margin:12px 0}}
th{{background:#1f4e78;color:#fff;padding:7px;text-align:right}}
td{{padding:6px 7px;border-bottom:1px solid #e3e3e3}}
tr:nth-child(even){{background:#f7f9fc}}
.kpi{{display:flex;flex-wrap:wrap;gap:12px;margin:18px 0}}
.kpi div{{background:#eef3f9;border-right:4px solid #1f4e78;padding:10px 14px;border-radius:4px;min-width:150px}}
.kpi b{{display:block;font-size:22px;color:#1f4e78}}
.note{{background:#fff8e1;border-right:4px solid #f0ad4e;padding:12px 16px;border-radius:4px}}
</style></head><body>
<h1>استخراج داده‌های منطقه ۱۷ شهرداری تهران</h1>
<p>تاریخ تهیه: {date.today().isoformat()} — منبع: OpenStreetMap</p>
<div class="kpi">
<div><b>{stats['total']:,}</b>رکورد نقطه‌ای</div>
<div><b>{stats['named']:,}</b>رکورد دارای نام</div>
<div><b>{stats['street_km']:,}</b>کیلومتر معبر</div>
<div><b>{bld_stats['buildings']:,}</b>ساختمان با قطعه</div>
<div><b>{bld_stats['addresses']:,}</b>نقطهٔ آدرس</div>
<div><b>۱۶</b>محله و ناحیه</div>
</div>
<h2>۱. روش کار</h2>
<p>داده‌ها از پایگاه داده آزاد OpenStreetMap (استخراج رسمی ایران، تاریخ به‌روزرسانی دسامبر ۲۰۲۶) گرفته شده است.
مرز منطقه ۱۷ از رابطه اداری شماره ۶۷۲۹۵۰۶ استخراج شد و همه عوارض نقطه‌ای، خطی و سطحی که مرکز آن‌ها داخل این چندضلعی است انتخاب شدند.
سپس داده‌ها پاک‌سازی، یکسان‌سازی و دسته‌بندی شدند.</p>
<p>در پاک‌سازی، {stats['dropped_boundary']} خط مرزی (با برچسب <code>boundary=administrative</code> و نام «مرز محله»)
و {stats['dropped_routes']} رابطهٔ مسیر حمل‌ونقل (اتوبوس، قطار و بزرگراه) از فهرست نقاط حذف شد؛ این‌ها عارضه نیستند.
همهٔ قطعات معبر، حتی بی‌نام، در لایهٔ معابر نگه داشته شد. هر نقطهٔ نقطه‌ای به محله و ناحیهٔ خود وصل شده است؛
تعداد نقاط خارج از هر محله: {stats['without_neighbourhood']}.</p>
<h2>۲. تعداد رکورد به تفکیک گروه</h2>
<table><tr><th>گروه</th><th>تعداد</th><th>سهم</th></tr>{grows}</table>
<h2>۳. پرتکرارترین انواع</h2>
<table><tr><th>گروه</th><th>نوع</th><th>تعداد</th><th>نمودار</th></tr>{crows}</table>
<h2>۴. خیابان‌های اصلی (بر اساس مجموع طول قطعات)</h2>
<table><tr><th>#</th><th>نام خیابان</th><th>طول (کیلومتر)</th><th></th></tr>{srows}</table>
<h2>۵. نواحی و محله‌ها: تعداد و تراکم نقاط</h2>
<p>مرز نواحی شهرداری (سطح ۱۰) و محله‌ها (سطح ۱۱) از همان استخراج است و به محدوده منطقه بریده شده است.
هر نقطه با موقعیت خود به محله وصل شده است. ستون تراکم، تعداد نقطه در هر کیلومترمربع است.</p>
<table><tr><th>محله / ناحیه</th><th>سطح</th><th>تعداد نقطه</th><th>تراکم (نقطه در کیلومترمربع)</th><th></th></tr>{arows}</table>
<p class="note">نواحی سطح ۱۰ روی محله‌ها می‌افتند؛ در جدول بالا هر کدام جدا شمرده شده‌اند و جمع ستون با جمع کل برابر نیست.
همچنین از سه ناحیهٔ شهرداری منطقه، فقط مرز ناحیه‌های ۲ و ۳ در OSM هست؛ برای
{sum(1 for r in rows if not r["zone"]):,} نقطه ({round(100 * sum(1 for r in rows if not r["zone"]) / len(rows))}٪) ستون ناحیه خالی است.
محله برای همهٔ نقاط پر است.</p>
<h2>۶. شبکهٔ معابر</h2>
<p>در این نسخه همهٔ قطعات معبر گرفته شده‌اند، از جمله {stats['unnamed_streets']:,} قطعهٔ بی‌نام.
جمع طول {stats['street_km']:,} کیلومتر است و {stats['walk_km']:,} کیلومتر آن پیاده‌رو، پله یا مسیر است.</p>
<table><tr><th>نوع معبر</th><th>طول (کیلومتر)</th><th></th></tr>{krows}</table>
<p>پوشش مشخصات فنی در همین {stats['streets']:,} قطعه:</p>
<table><tr><th>مشخصه</th><th>تعداد قطعه دارای مقدار</th><th>سهم</th></tr>{attr_rows}</table>
<p class="note">این ستون‌ها از OSM گرفته شده‌اند. مقدار جایگزین یا حدسی برای قطعه‌های خالی نساختیم؛
پر کردن آن‌ها کار پیمایش میدانی است.</p>
<h2>۷. ساختمان و آدرس</h2>
<table>
<tr><th>شاخص</th><th>مقدار</th></tr>
<tr><td>ساختمان با قطعهٔ زمین</td><td>{bld_stats['buildings']:,}</td></tr>
<tr><td>ساختمان دارای نام</td><td>{bld_stats['buildings_named']:,}</td></tr>
<tr><td>ساختمان دارای خیابان و پلاک</td><td>{bld_stats['buildings_with_addr']:,}</td></tr>
<tr><td>ساختمان دارای تعداد طبقه</td><td>{bld_stats['buildings_with_levels']:,}</td></tr>
<tr><td>جمع مساحت قطعه‌ها (کیلومترمربع)</td><td>{bld_stats['buildings_area_km2']:,}</td></tr>
<tr><td>نقطهٔ آدرس</td><td>{bld_stats['addresses']:,}</td></tr>
<tr><td>نقطهٔ آدرس با نام خیابان</td><td>{bld_stats['addresses_with_street']:,}</td></tr>
</table>
<p class="note">پوشش ساختمان در OSM این منطقه کم است: فقط {bld_stats['buildings']:,} قطعه ثبت شده و
جمع مساحت آن‌ها {bld_stats['buildings_area_km2']:,} کیلومترمربع از {bld_stats['district_km2']} کیلومترمربع منطقه است.
برای تحلیل کاربری زمین باید قطعه‌های شهرداری اضافه شوند.</p>
<h2>۸. دسترسی ۵ دقیقه‌ای به خدمات</h2>
<p>برای هر محله، سهم مساحت که در فاصلهٔ ۴۰۰ متری (حدود ۵ دقیقه پیاده) یک مدرسه، داروخانه، پارک یا نانوایی است حساب شده است.
فاصله خط مستقیم است، نه فاصلهٔ شبکهٔ معابر. در شعاع ۸۰۰ متری (۱۰ دقیقه) سهم همه خدمات در همه محله‌ها نزدیک ۱۰۰٪ است.</p>
<table><tr><th>محله / ناحیه</th><th>سطح</th><th>مدرسه</th><th>سهم ۴۰۰م (٪)</th><th>داروخانه</th><th>سهم ۴۰۰م (٪)</th><th>پارک</th><th>سهم ۴۰۰م (٪)</th><th>نانوایی</th><th>سهم ۴۰۰م (٪)</th></tr>{access_rows}</table>
<p><b>نتیجه:</b> ضعیف‌ترین محله در دسترسی ۵ دقیقه‌ای بلورسازی است؛ نانوایی در ۴۰۰ متری ندارد و فقط ۳۱٫۷٪ مساحت آن به مدرسه نزدیک است.</p>
<h2>۹. کیفیت معابر</h2>
<p>هر قطعهٔ معبر از برچسب‌های خود در OSM نمره گرفت. شاخص کیفیت از ۰ تا ۱۰۰ از چهار جزء ساخته شده است:
آسفالت ۴۵٪، روشنایی ۲۵٪، پیاده‌رو ۱۵٪ و عرض ثبت‌شده ۱۵٪. هر جزء سهم طول معبر است، نه تعداد قطعه.</p>
<div class="kpi">
<div><b>{pqd['quality_index']}</b>شاخص کیفیت منطقه (از ۱۰۰)</div>
<div><b>{pqd['tagged_surface_pct']}٪</b>معبر با روسازی ثبت‌شده</div>
<div><b>{pqd['surface_pct']['asphalt']}٪</b>آسفالت</div>
<div><b>{pqd['lit_pct']}٪</b>روشنایی ثبت‌شده</div>
<div><b>{pqd['sidewalk_pct']}٪</b>پیاده‌رو ثبت‌شده</div>
<div><b>{pqd['width_pct']}٪</b>عرض ثبت‌شده</div>
</div>
<table><tr><th>محله</th><th>طول معبر (کیلومتر)</th><th>آسفالت (٪)</th><th>روسازی ثبت‌شده (٪)</th>
<th>روشنایی (٪)</th><th>پیاده‌رو (٪)</th><th>عرض (٪)</th><th>نام‌گذاری (٪)</th><th>شاخص</th><th></th></tr>{pqrows}</table>
<p><b>تفکیک:</b> سواره‌رو {pqdr['street_km']} کیلومتر با شاخص {pqdr['quality_index']} و
پیاده‌رو {pqpe['street_km']} کیلومتر با شاخص {pqpe['quality_index']}.</p>
<p><b>نتیجه:</b> بهترین محله {html.escape(pq_best['neighbourhood'])} با شاخص {pq_best['quality_index']} و
ضعیف‌ترین محله {html.escape(pq_worst['neighbourhood'])} با شاخص {pq_worst['quality_index']} است.</p>
<p class="note">شاخص پایین همیشه به معنی معبر بد نیست. در {round(100 - pqd['tagged_surface_pct'])}٪ از طول معبر برچسب روسازی،
در {pqd['lit_unknown_pct']}٪ برچسب روشنایی و در همهٔ طول برچسب 
<code>smoothness</code> غایب است. برچسب غایب «ناشناخته» شمرده شده، نه «ضعیف»؛ ولی در شاخص سهمی نمی‌گیرد.
برای قضاوت نهایی باید این برچسب‌ها با پیمایش میدانی پر شوند. لایهٔ رنگی «کیفیت معابر» در نقشه همین شاخص را برای هر محله نشان می‌دهد.</p>
<h2>۱۰. کیفیت تجربه فرهنگی، هویت محلی، اعتماد (جانشین) و حس تعلق</h2>
<p>این چهار شاخص برای ۱۴ محله از داده‌های موجود همین پروژه ساخته شده‌اند؛ منبع دادهٔ جدیدی اضافه نشده است.
نمره‌ها از ۰ تا ۱۰۰ هستند و سقف هر جزء «دو برابر میانهٔ منطقه» است. برای هر شاخص، نمرهٔ خام و نمرهٔ اصلاح‌شده آمده است.
ضریب تصحیح پوشش از شدت نقشه‌نگاری هر محله در OSM ساخته شده و به بازهٔ ۰٫۵ تا ۲٫۰ محدود شده است.</p>
<h3>۱۰-۱. کیفیت تجربه فرهنگی</h3>
<p>وزن اجزا: عرضهٔ مکان فرهنگی ۳۰٪، دسترسی ۵۰۰ متری ۳۵٪، تنوع انواع ۲۰٪ و فضای شخص سوم ۱۵٪.
در کل منطقه {ci_d['culture']} مکان فرهنگی، {ci_d['heritage']} نشانهٔ تاریخی و {ci_d['third']} فضای شخص سوم ثبت شده و میانهٔ فاصلهٔ ساختمان‌ها تا مکان فرهنگی {ci_d['median_distance_m']} متر است.</p>
<table><tr><th>محله</th><th>مکان فرهنگی</th><th>در ۱۰ هزار نفر</th><th>دسترسی ۵۰۰م (٪)</th>
<th>میانهٔ فاصله (متر)</th><th>فضای شخص سوم</th><th>خام</th><th>اصلاح‌شده</th><th>رتبه</th><th></th></tr>{ci_tr}</table>
<p><b>نتیجه:</b> بیشترین نمرهٔ اصلاح‌شده {ci_best} ({ci_best_s}) و کمترین {ci_worst} ({ci_worst_s}).</p>
<h3>۱۰-۲. هویت محلی</h3>
<p>وزن اجزا: نشانهٔ تاریخی ۳۵٪، لنگر محله ۳۰٪، معابر نام‌دار ۲۰٪ و نقاط نام‌دار ۱۵٪.
در کل منطقه {ci_d['anchors']} لنگر محله ثبت شده است.</p>
<table><tr><th>محله</th><th>نشانهٔ تاریخی</th><th>در کیلومترمربع</th><th>لنگر</th><th>در ۱۰ هزار نفر</th>
<th>معابر نام‌دار (٪)</th><th>نقاط نام‌دار (٪)</th><th>خام</th><th>اصلاح‌شده</th><th>رتبه</th><th></th></tr>{id_tr}</table>
<p><b>نتیجه:</b> بیشترین نمرهٔ اصلاح‌شده {html.escape(id_best['neighbourhood'])} ({id_best['score']}) و کمترین {html.escape(id_worst['neighbourhood'])} ({id_worst['score']}).</p>
<h3>۱۰-۳. اعتماد اجتماعی (جانشین)</h3>
<p class="note">{html.escape(tp_stats['warning'])} وزن اجزا: نهاد محلی به ازای ۱۰ هزار نفر ۴۰٪، فضای شخص سوم به ازای ۱۰ هزار نفر ۴۰٪ و تنوع نهادها ۲۰٪.
در کل منطقه {tp_d['institutions']} نهاد محلی ({tp_d['institution_types']} نوع) و {tp_d['third_places']} فضای شخص سوم ثبت شده است.</p>
<table><tr><th>محله</th><th>نهاد</th><th>در ۱۰ هزار نفر</th><th>انواع نهاد</th><th>فضای شخص سوم</th>
<th>در ۱۰ هزار نفر</th><th>خام</th><th>اصلاح‌شده</th><th>رتبه</th><th>پایداری شمار</th><th></th></tr>{tp_tr}</table>
<p><b>نتیجه:</b> بیشترین نمرهٔ اصلاح‌شده {html.escape(tp_best['neighbourhood'])} ({tp_best['score']}) و کمترین {html.escape(tp_worst['neighbourhood'])} ({tp_worst['score']}).</p>
<h3>۱۰-۴. حس تعلق</h3>
<p class="note">{html.escape(bl_stats['warning'])} وزن اجزا: لنگر محله به ازای ۱۰ هزار نفر ۳۰٪، دسترسی به نیاز روزانه در ۱۵۰ متر ۲۵٪،
مکان غیررسمی به ازای ۱۰ هزار نفر ۲۵٪ و معابر نام‌دار ۲۰٪. در کل منطقه {bl_d['anchors']} لنگر و {bl_d['informal']} مکان غیررسمی ثبت شده،
{bl_d['buildings_within_150m_pct']}٪ ساختمان‌ها در ۱۵۰ متری نیاز روزانه‌اند و میانهٔ فاصله {bl_d['median_daily_distance_m']} متر است.
برای دسترسی روزانه شعاع ۱۵۰ متر به کار رفت، چون در شعاع ۴۰۰ متر همهٔ محله‌ها به ۱۰۰٪ می‌رسیدند.</p>
<table><tr><th>محله</th><th>لنگر</th><th>در ۱۰ هزار نفر</th><th>مکان غیررسمی</th><th>در ۱۰ هزار نفر</th>
<th>نیاز روزانه در ۱۵۰م (٪)</th><th>میانهٔ فاصله (متر)</th><th>معابر نام‌دار (٪)</th><th>خام</th><th>اصلاح‌شده</th><th>رتبه</th><th>پایداری شمار</th><th></th></tr>{bl_tr}</table>
<p><b>نتیجه:</b> بیشترین نمرهٔ اصلاح‌شده {html.escape(bl_best['neighbourhood'])} ({bl_best['score']}) و کمترین {html.escape(bl_worst['neighbourhood'])} ({bl_worst['score']}).</p>
<div class="note">
<p><b>محدودیت‌های مشترک:</b></p>
<ul>
<li>هر چهار شاخص جانشین‌اند و سنجش مستقیم نیستند. اعتماد و تعلق از روی شمار مکان‌ها تخمین زده شده‌اند، نه از پرسش از مردم.</li>
<li>نمرهٔ خام با شدت نقشه‌نگاری OSM همبستگی دارد: فرهنگی {ci_stats['bias']['culture_vs_mapping']}، هویتی {ci_stats['bias']['identity_vs_mapping']}، اعتماد {tp_d['bias_vs_mapping']} و تعلق {bl_d['bias_vs_mapping']}. تصحیح پوشش این اثر را کم می‌کند، ولی حذف نمی‌کند.</li>
<li>شمار مکان‌ها در بعضی محله‌ها کم است (مثلاً فقط {ci_d['culture']} مکان فرهنگی در کل منطقه) و رتبهٔ آن‌ها ناپایدار است. برچسب پایداری شمار فقط به شمار مشاهده‌ها اشاره دارد، نه به اعتبار شاخص.</li>
<li>در تعلق، جلیلی تنها محله‌ای است که پایداری شمار آن low است.</li>
<li>در شاخص‌های اعتماد و تعلق، مکان ثبت‌شده ممکن است تعطیل، خالی یا خصوصی باشد؛ دادهٔ بهره‌برداری و دسترسی واقعی نداریم.</li>
<li>مدرسه و مسجد به کل شهر خدمت می‌کنند، نه فقط به محله؛ و بعضی سرای محله‌ها در OSM ثبت نشده‌اند.</li>
<li>برای سنجش واقعی اعتماد و تعلق، یک پیمایش کوتاه محله‌ای (۵ تا ۸ پرسش، دست‌کم ۱۰۰ نفر در هر محله) لازم است.</li>
</ul>
<p>لایه‌های رنگی «کیفیت تجربه فرهنگی»، «هویت محلی»، «اعتماد جانشین» و «حس تعلق» در نقشه همین چهار شاخص را برای هر محله نشان می‌دهند؛ لایهٔ اعتماد با خط‌چین مشخص شده است.</p>
</div>
<h2>۱۱. کیفیت داده</h2>
<table>
<tr><th>شاخص</th><th>تعداد رکورد</th></tr>
<tr><td>دارای شماره تلفن</td><td>{stats['with_phone']:,}</td></tr>
<tr><td>دارای وبگاه</td><td>{stats['with_web']:,}</td></tr>
<tr><td>دارای ساعت کاری</td><td>{stats['with_hours']:,}</td></tr>
<tr><td>دارای آدرس</td><td>{stats['with_addr']:,}</td></tr>
<tr><td>بدون نام</td><td>{stats['total'] - stats['named']:,}</td></tr>
<tr><td>معبر بی‌نام</td><td>{stats['unnamed_streets']:,}</td></tr>
</table>
<h2>۱۲. محدودیت‌ها</h2>
<div class="note">
<p><b>این داده از گوگل مپ نیست.</b> استخراج انبوه از Google Maps با شرایط استفاده گوگل و قوانین آن مغایر است و فقط با
Places API و هزینه پرداختی انجام می‌شود. داده بالا از OpenStreetMap است که آزاد و قابل استفاده است.</p>
<p>پوشش OpenStreetMap در تهران کامل نیست. برای نمونه فقط {stats['with_phone']:,} رکورد از {stats['total']:,} رکورد شماره تلفن دارد.
برای داده کامل تجاری، استفاده از Google Places API یا کسب‌وکارهای ایرانی لازم است.</p>
</div>
<h2>۱۳. فایل‌های خروجی</h2>
<table>
<tr><th>فایل</th><th>محتوا</th></tr>
<tr><td>region17_pois.xlsx</td><td>کاربرگ اکسل با شیت جداگانه برای هر گروه</td></tr>
<tr><td>region17_pois.csv</td><td>فایل CSV همه رکوردها (UTF-8)</td></tr>
<tr><td>region17_streets.csv</td><td>قطعات خیابان با طول و مشخصات</td></tr>
<tr><td>region17_pois.geojson</td><td>لایه مکانی برای GIS</td></tr>
<tr><td>region17_map.html</td><td>نقشه تعاملی با فیلتر گروه و محله</td></tr>
<tr><td>areas_17.geojson</td><td>مرز نواحی و محله‌های منطقه</td></tr>
<tr><td>region17_buildings.geojson</td><td>قطعهٔ ساختمان‌ها</td></tr>
<tr><td>region17_buildings.csv</td><td>ساختمان‌ها با مساحت و آدرس</td></tr>
<tr><td>region17_addresses.csv</td><td>نقاط آدرس</td></tr>
<tr><td>region17_access.csv</td><td>دسترسی هر محله به چهار خدمت</td></tr>
<tr><td>region17_passage_quality.csv</td><td>کیفیت معابر هر محله</td></tr>
<tr><td>region17_culture_identity.csv</td><td>کیفیت تجربه فرهنگی و هویت محلی هر محله</td></tr>
<tr><td>region17_trust_proxy.csv</td><td>اعتماد اجتماعی (جانشین) هر محله</td></tr>
<tr><td>region17_belonging.csv</td><td>حس تعلق هر محله</td></tr>
</table>
</body></html>"""
open("out/region17_report.html", "w", encoding="utf-8").write(report)
print("report + map written")
