"""Lance TOUT le pipeline temps reel en une commande.
   python run_all.py            -> demarre tout
   python run_all.py --reset    -> vide aussi MongoDB (demo propre)
   Ctrl+C                       -> arrete tout
"""
import os, socket, subprocess, sys, time, webbrowser
import redis
from ingest import PORTS
from pymongo.errors import ConnectionFailure
from pymongo import MongoClient

PY = sys.executable
RESET = "--reset" in sys.argv
os.chdir(os.path.dirname(os.path.abspath(__file__)))
compose = ["docker", "compose"]
try:
    socket.create_connection(("127.0.0.1", 1883), timeout=2).close()
except OSError:
    compose.extend(["--profile", "broker"])

print("1/4 Demarrage de Docker...")
subprocess.run(compose + ["up", "-d"], check=True)
print("2/4 Verification des services...")
mongo = MongoClient("127.0.0.1", 27018, serverSelectionTimeoutMS=1000)
streams = {t: redis.Redis(port=p, socket_timeout=1) for t, p in PORTS.items()}

for attempt in range(30):
    try:
        socket.create_connection(("127.0.0.1", 1883), timeout=1).close()
        mongo.admin.command("ping")
        for node in streams.values():
            node.ping()
        break
    except (ConnectionFailure, redis.RedisError, OSError):
        if attempt == 29:
            raise
        time.sleep(1)

if RESET:
    for turbine, node in streams.items():
        node.delete(f"wind:pending:{turbine}")
    mongo.wind_farm.measures.drop()
mongo.close()

# 3) Lancement des scripts (logs dans logs/)
print("3/4 Lancement du pipeline...")
os.makedirs("logs", exist_ok=True)
procs = []
if os.path.exists("logs/stop"):
    os.remove("logs/stop")

def start(name, args):
    log = open(os.path.join("logs", name + ".log"), "w", encoding="utf-8")
    procs.append((name, subprocess.Popen([PY, "-u"] + args, stdout=log, stderr=subprocess.STDOUT)))
    print(f"    OK  {name}")

try:
    start("ingest", ["ingest.py"])
    start("store", ["store.py"])
    time.sleep(2)
    for turbine in PORTS:
        start(turbine, ["generate.py", turbine])

    # 4) Dashboard
    print("4/4 Lancement du dashboard...")
    procs.append(("dashboard", subprocess.Popen(
        [PY, "-m", "streamlit", "run", "dashboard.py", "--server.address", "127.0.0.1", "--server.headless", "true",
         "--browser.gatherUsageStats", "false"], stdin=subprocess.DEVNULL,
        stdout=open(os.path.join("logs", "dashboard.log"), "w"), stderr=subprocess.STDOUT)))
    time.sleep(4)
    webbrowser.open("http://localhost:8501")
    print("\nTout tourne. Dashboard : http://localhost:8501   (Ctrl+C pour tout arreter)\n")

    while not os.path.exists("logs/stop"):
        time.sleep(2)
        for name, process in procs:
            if process.poll() is not None:
                sys.exit(f"{name} stopped. See logs/{name}.log")
except KeyboardInterrupt:
    print("\nArret en cours...")
finally:
    for _, p in procs:
        p.terminate()
