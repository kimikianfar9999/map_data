"""Validate OSM green space per capita for region 17 against municipal figures.

Municipal reference (Wikipedia, citing region 17 municipality data): 69 parks,
1,038,928 m2 green space. Published per-capita figure: about 3.3 m2/person.
OSM estimate: out/green_stats.json.
Output: out/region17_green_validation.csv, out/green_validation.json
"""
import csv
import json

green = json.load(open("out/green_stats.json"))
pop_rows = list(csv.DictReader(open("out/region17_population.csv", encoding="utf-8-sig")))
pop_14 = sum(int(r["population"]) for r in pop_rows)

# municipal reference values
MUNI_AREA_M2 = 1_038_928
MUNI_PARKS = 69
MUNI_POP = 348_589  # 1395 census, region 17
PUBLISHED_PER_CAPITA = 3.3

osm_area = green["green_area_m2"]
osm_sites = green["green_sites"]
osm_per_capita_14 = round(osm_area / pop_14, 2)
osm_per_capita_official = round(osm_area / MUNI_POP, 2)
muni_per_capita_official = round(MUNI_AREA_M2 / MUNI_POP, 2)
muni_per_capita_14 = round(MUNI_AREA_M2 / pop_14, 2)
coverage = round(osm_area / MUNI_AREA_M2 * 100, 1)
gap_m2 = MUNI_AREA_M2 - osm_area

rows = [
    {"metric": "green_area_m2", "osm": osm_area, "municipal": MUNI_AREA_M2,
     "note": "OSM includes parks, gardens, grass and playgrounds; municipal figure is 69 parks."},
    {"metric": "green_sites", "osm": osm_sites, "municipal": MUNI_PARKS,
     "note": "OSM counts more, smaller fragments; municipal count is parks."},
    {"metric": "population", "osm": pop_14, "municipal": MUNI_POP,
     "note": "OSM analysis uses 14-neighbourhood population; municipal uses 1395 census."},
    {"metric": "green_m2_per_person", "osm": osm_per_capita_14,
     "municipal": muni_per_capita_official,
     "note": "OSM per capita uses 14-neighbourhood population; municipal uses census population."},
    {"metric": "green_m2_per_person_same_pop", "osm": osm_per_capita_official,
     "municipal": muni_per_capita_official,
     "note": "Both use the 1395 census population for a like-for-like comparison."},
]

with open("out/region17_green_validation.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=["metric", "osm", "municipal", "note"])
    w.writeheader()
    for r in rows:
        w.writerow(r)

out = {
    "osm": {
        "green_area_m2": osm_area,
        "green_sites": osm_sites,
        "population": pop_14,
        "green_m2_per_person": osm_per_capita_14,
        "green_m2_per_person_official_pop": osm_per_capita_official,
    },
    "municipal": {
        "green_area_m2": MUNI_AREA_M2,
        "parks": MUNI_PARKS,
        "population_1395": MUNI_POP,
        "green_m2_per_person": muni_per_capita_official,
        "published_per_capita": PUBLISHED_PER_CAPITA,
        "source": "Wikipedia (fa) citing region 17 municipality data; Asr Shahvand (2020) for 3.3 m2",
        "source_urls": [
            "https://fa.wikipedia.org/wiki/منطقه_۱۷_شهرداری_تهران",
            "https://asrshahrvand.com/منطقه-۱۷-نواحی-شهرداری-سرای-محلات/25001",
        ],
    },
    "comparison": {
        "osm_share_of_municipal_area_pct": coverage,
        "missing_area_m2": gap_m2,
        "osm_undercount": True,
        "conclusion": "OSM green area covers about 57% of the municipal figure; 2.1 m2/person is a lower bound. The municipal figure gives about 3.0 m2/person with the 1395 census, close to the published 3.3.",
    },
}
json.dump(out, open("out/green_validation.json", "w"), ensure_ascii=False, indent=1)

print(f"OSM: {osm_area:,} m2, {osm_sites} sites -> {osm_per_capita_14} m2/person (14-nb pop)")
print(f"OSM with official pop: {osm_per_capita_official} m2/person")
print(f"Municipal: {MUNI_AREA_M2:,} m2, {MUNI_PARKS} parks -> {muni_per_capita_official} m2/person (official pop)")
print(f"OSM share of municipal area: {coverage}% (missing {gap_m2:,} m2)")
