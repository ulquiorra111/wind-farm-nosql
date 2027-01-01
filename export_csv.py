"""Exporte MongoDB -> measures.csv (pour Power BI), sans pandas."""
import csv
from pymongo import MongoClient

col = MongoClient("127.0.0.1", 27018)["wind_farm"]["measures"]
fields = ["turbine_id", "ts", "wind_speed", "power", "energy", "row"]
n = 0
with open("measures.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(fields)
    for d in col.find({}, {"_id": 0}).sort([("turbine_id", 1), ("ts", 1)]):
        w.writerow([d.get(k) for k in fields])
        n += 1
print(f"{n} mesures exportees vers measures.csv")
