"""Simulate one turbine at one sample per second."""
import argparse
import json
import random
import time
from datetime import datetime

import paho.mqtt.client as mqtt

from ingest import TOPIC

# Wind mean, deviation, bounds, power bounds, energy cap, missing probability.
PROFILES = {
    "T101": (5.982132, 2.526811, 0.1, 21.56, -15.41, 2068.89, 412, 0.08),
    "T102": (6.379473, 2.707100, 0.091922, 21.32, -17.709999, 2067.636475, 472, 0.05),
    "T103": (6.168942, 2.729510, 0.114947, 22.91, -16.652830, 2072.454590, 438, 0.02),
}


def generate_message(turbine, row):
    mean, std, low, high, pmin, pmax, cap, missing = PROFILES[turbine]
    wind = power = None
    if random.random() >= missing:
        wind = round(min(high, max(low, random.gauss(mean, std))), 3)
        if random.random() >= missing:
            power = wind * random.gauss(90, 25)
            if random.random() < 0.1:
                power = -abs(power)
            power = round(min(pmax, max(pmin, power)), 2)
    energy = min(cap, max(0, power or 0) * 0.25)
    return {"turbine_id": turbine, "# row": row, "data": {
        "# Date and time": datetime.now().isoformat(" ", timespec="milliseconds"),
        "Wind speed (m/s)": wind,
        "Power (kW)": power,
        "Energy Export (kWh)": round(energy, 2),
    }}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("turbine", choices=PROFILES)
    turbine = parser.parse_args().turbine
    client = mqtt.Client()
    client.connect("127.0.0.1", 1883)
    client.loop_start()
    row = 0
    while True:
        payload = json.dumps(generate_message(turbine, row))
        client.publish(TOPIC + turbine, payload).wait_for_publish()
        row += 1
        time.sleep(1)
