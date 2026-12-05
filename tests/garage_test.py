"""Garage (saved cars + log books) test. Runs anywhere: python tests/garage_test.py"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import onlyscans as O   # noqa: E402

VIN = "JTMBF4DV0AD000000"


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        sys.exit(1)


def report(codes, vin=VIN, when="2026-12-01T10:00:00"):
    return {"scanned_at": when, "vin": vin, "protocol": "ISO 15765-4 CAN",
            "vehicle": {"make": "toyota", "make_name": "Toyota", "year": 2010},
            "mil": [{"ecu": "7E8", "mil_on": bool(codes), "count": len(codes)}],
            "codes": [{"code": c, "type": "stored", "module": "Engine", "description": "x", "status": ""} for c in codes],
            "live_snapshot": [{"name": "Odometer", "display": "238,450 km"}], "monitor_tests": [], "raw_log": []}


g = O.Garage(tempfile.mkdtemp())
car = g.create("Kathy's car", "2010 Toyota RAV4", VIN.lower(), 2010, "toyota")
check(car["vin"] == VIN and g.find_vin(VIN) == car["id"], "car created, found by VIN")
try:
    g.create("Duplicate", vin=VIN)
    check(False, "duplicate VIN rejected")
except RuntimeError:
    check(True, "duplicate VIN rejected")

s1 = g.add_scan(car["id"], report(["P0171", "P0420"]))
s2 = g.add_scan(car["id"], report(["P0171"], when="2026-12-04T09:00:00"))
check(g.scan_report(car["id"], s1)["codes"][1]["code"] == "P0420", "full scan report stored and reopened")
c1 = g.save_chat(car["id"], None, [{"role": "user", "text": "Why lean?"}, {"role": "ai", "text": "Vacuum leak.", "cost": 0.01}], 0.01)
c1b = g.save_chat(car["id"], c1, [{"role": "user", "text": "Why lean?"}, {"role": "ai", "text": "Vacuum leak."},
                                  {"role": "user", "text": "Where?"}, {"role": "ai", "text": "PCV hose."}], 0.02)
check(c1 == c1b and len(g.get(car["id"])["log"]) == 3, "conversation updated in place, not duplicated")
e = g.save_entry(car["id"], {"type": "repair", "at": "2026-12-02", "title": "Replaced PCV hose", "mileage": "148,200",
                             "cost": "$12", "codes": ["P0171"], "notes": "cracked"})
g.save_entry(car["id"], dict(e, cost="$14"))
log = g.get(car["id"])["log"]
check([x["type"] for x in log] == ["scan", "repair", "chat", "scan"] or len(log) == 4, "log book has 4 entries")
check(next(x for x in log if x["type"] == "repair")["cost"] == "$14", "repair edited")
summary = g.summary(g.get(car["id"]))
check(summary["counts"] == {"scan": 2, "chat": 1, "repair": 1} and summary["last_codes"] == 1, "car summary counts")

h = g.history_for_ai(car["id"])
check("Kathy's car" in h and "Replaced PCV hose" in h and "P0420" in h and "PCV hose." in h, "AI history includes repairs, past codes, conversations")

for bad in ("../config", "..\\x", "", None, "A" * 40):
    try:
        g.get(bad)
        check(False, f"bad id {bad!r} rejected")
    except RuntimeError:
        pass
check(True, "path-like ids rejected")

backup = json.loads(json.dumps(g.export()))
g.delete_entry(car["id"], s1)
check(not os.path.exists(g._scan_file(car["id"], s1)), "deleting a scan removes its report file")
g2 = O.Garage(tempfile.mkdtemp())
check(g2.import_(backup) == {"added": 1, "merged": 0} and len(g2.get(car["id"])["log"]) == 4, "restore into an empty garage")
check(g.import_(backup) == {"added": 0, "merged": 1} and len(g.get(car["id"])["log"]) == 4, "restore merges the deleted scan back")
check(g2.scan_report(car["id"], s2)["vin"] == VIN, "restored scans reopen")
# automatic backups before updates
paths = []
for i in range(12):
    paths.append(g.auto_backup(f"before-9.9.{i}"))
    if i == 0:
        b0 = json.load(open(paths[0]))
        check(len(b0["cars"]) == 1 and len(b0["cars"][0]["scans"]) == 2 and b0["schema"] == O.GARAGE_SCHEMA, "automatic backup is complete")
names = sorted(os.listdir(g.backup_dir()))
check(len(names) <= O.GARAGE_KEEP_BACKUPS and os.path.basename(paths[-1]) in names, "only the newest backups are kept")

# a car saved by a newer version is never overwritten
newer = g.create("Future car")
raw = json.load(open(g._file(newer["id"]))); raw["schema"] = O.GARAGE_SCHEMA + 1; raw["future_field"] = 1
json.dump(raw, open(g._file(newer["id"]), "w"))
try:
    g.save_entry(newer["id"], {"type": "note", "title": "x"})
    check(False, "newer-format car protected")
except RuntimeError:
    check(json.load(open(g._file(newer["id"])))["future_field"] == 1, "newer-format car is not overwritten")
try:
    g.import_(dict(backup, schema=O.GARAGE_SCHEMA + 1))
    check(False, "newer-format backup refused")
except RuntimeError:
    check(True, "newer-format backup refused")

# an unreadable car file is reported and left exactly as it was
bad = os.path.join(g.dir, "abcdef123456.json"); open(bad, "w").write("{not json")
cars = g.cars()
check("abcdef123456.json" in g.damaged and open(bad).read() == "{not json", "unreadable file reported and left untouched")
os.remove(bad); os.remove(g._file(newer["id"]))

g.delete_car(car["id"])
check(g.cars() == [] and os.listdir(os.path.join(g.dir, "scans")) == [], "deleting a car removes everything")
print("GARAGE OK")
