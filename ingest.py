"""Validate MQTT measurements before routing them to Redis."""
import json
import math
from datetime import datetime

import paho.mqtt.client as mqtt
import redis

PORTS = {"T101": 6379, "T102": 6380, "T103": 6381}
TOPIC = "wind/turbine/data/"


def nodes():
    return {t: redis.Redis(port=p, decode_responses=True) for t, p in PORTS.items()}


def clean(value):
    if value is None:
        return None
    if type(value) not in (float, int):
        raise ValueError("Expected a number")
    return value if math.isfinite(value) else None


def parse(payload, topic):
    raw = json.loads(payload)
    turbine = raw["turbine_id"]
    if turbine not in PORTS or topic != TOPIC + turbine:
        raise ValueError("Invalid turbine or topic")
    row = raw["# row"]
    if type(row) is not int or row < 0:
        raise ValueError("Invalid row")
    data = raw["data"]
    ts = data["# Date and time"]
    datetime.strptime(ts, "%Y-%m-%d %H:%M:%S.%f")
    return dict(turbine_id=turbine, row=row, ts=ts,
                wind_speed=clean(data["Wind speed (m/s)"]),
                power=clean(data["Power (kW)"]),
                energy=clean(data["Energy Export (kWh)"]))


def on_message(client, streams, msg):
    try:
        doc = parse(msg.payload, msg.topic)
    except (ValueError, TypeError, KeyError, OverflowError) as exc:
        print("Rejected message:", exc)
        return
    turbine = doc["turbine_id"]
    streams[turbine].xadd(f"wind:pending:{turbine}", {"json": json.dumps(doc, allow_nan=False)})


def subscribe(client, userdata, flags, rc):
    if rc == 0:
        client.subscribe(TOPIC + "#")


if __name__ == "__main__":
    client = mqtt.Client(userdata=nodes())
    client.on_connect = subscribe
    client.on_message = on_message
    client.connect("127.0.0.1", 1883, 60)
    client.loop_forever()
