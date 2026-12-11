"""Find administrative boundary relations of Tehran District 17 in the Iran extract."""
import re
import osmium

PBF = "data/iran.osm.pbf"
PAT = re.compile(r"(۱۷|17)")

class H(osmium.SimpleHandler):
    def relation(self, r):
        t = r.tags
        if t.get("boundary") != "administrative":
            return
        if t.get("admin_level") not in ("8", "9", "10"):
            return
        name = (t.get("name") or "") + " " + (t.get("name:en") or "")
        if not PAT.search(name):
            return
        if "تهران" not in (t.get("name") or "") and "Tehran" not in (t.get("name:en") or ""):
            return
        print(r.id, "|", t.get("admin_level"), "|", t.get("name"), "|",
              t.get("name:en"), "| members:", len(r.members))

H().apply_file(PBF, locations=False)
