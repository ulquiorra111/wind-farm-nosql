"""Drain Redis queues only after MongoDB acknowledges the writes."""
import json
import time
from datetime import datetime

from pymongo import MongoClient

from ingest import nodes


def drain(turbine, node, collection):
    key = f"wind:pending:{turbine}"
    entries = node.xrange(key, count=100)
    for entry_id, fields in entries:
        doc = json.loads(fields["json"])
        doc["ts"] = datetime.strptime(doc["ts"], "%Y-%m-%d %H:%M:%S.%f")
        # A retry after a crash between upsert and XDEL uses the same key.
        identity = {k: doc[k] for k in ("turbine_id", "ts", "row")}
        collection.update_one(identity, {"$setOnInsert": doc}, upsert=True)
        node.xdel(key, entry_id)
    return len(entries)


if __name__ == "__main__":
    streams = nodes()
    measures = MongoClient("127.0.0.1", 27018).wind_farm.measures
    measures.create_index([("turbine_id", 1), ("ts", -1)])
    while True:
        count = sum(drain(t, node, measures) for t, node in streams.items())
        if not count:
            time.sleep(0.2)
