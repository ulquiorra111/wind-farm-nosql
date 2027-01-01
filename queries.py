"""ETAPE C : les 4 requetes MongoDB."""
from pymongo import MongoClient
col = MongoClient("localhost", 27018)["wind_farm"]["measures"]

def show(title, pipeline):
    print(f"\n=== {title} ===")
    for r in col.aggregate(pipeline):
        print(r)

# 1) Vitesse moyenne du vent par eolienne et par minute
#    (null ignores automatiquement par $avg)
show("1. Vitesse moyenne du vent / eolienne / minute", [
    {"$match": {"wind_speed": {"$ne": None}}},
    {"$group": {
        "_id": {"turbine": "$turbine_id",
                "minute": {"$dateToString": {"format": "%Y-%m-%d %H:%M", "date": "$ts"}}},
        "avg_wind": {"$avg": "$wind_speed"}}},
    {"$sort": {"_id.turbine": 1, "_id.minute": 1}},
])

# 2) Efficacite = puissance / vitesse du vent (par eolienne)
show("2. Efficacite de production (kW par m/s)", [
    {"$match": {"wind_speed": {"$gt": 0}, "power": {"$ne": None}}},
    {"$project": {"turbine_id": 1, "eff": {"$divide": ["$power", "$wind_speed"]}}},
    {"$group": {"_id": "$turbine_id", "avg_efficiency": {"$avg": "$eff"}}},
    {"$sort": {"_id": 1}},
])

# 3) Production d'energie quotidienne par eolienne
show("3. Energie quotidienne (kWh) / eolienne", [
    {"$group": {
        "_id": {"turbine": "$turbine_id",
                "day": {"$dateToString": {"format": "%Y-%m-%d", "date": "$ts"}}},
        "energy_kwh": {"$sum": "$energy"}}},
    {"$sort": {"_id.turbine": 1, "_id.day": 1}},
])

# 4) Energie totale exportee depuis le debut
show("4. Energie totale exportee (kWh)", [
    {"$group": {"_id": None, "total_energy_kwh": {"$sum": "$energy"}}},
])
