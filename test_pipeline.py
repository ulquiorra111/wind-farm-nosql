import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import fakeredis
import mongomock

from generate import generate_message
from ingest import PORTS, TOPIC, on_message, parse
from store import drain


class Pipeline(unittest.TestCase):
    def setUp(self):
        self.db = mongomock.MongoClient()
        self.col = self.db.wind_farm.measures
        self.nodes = {t: fakeredis.FakeRedis(decode_responses=True) for t in PORTS}

    def send(self, turbine):
        msg = SimpleNamespace(topic=TOPIC + turbine,
                              payload=json.dumps(generate_message(turbine, 1)))
        on_message(None, self.nodes, msg)
        return msg

    def test_replay(self):
        self.send("T101")
        node = self.nodes["T101"]
        with patch.object(node, "xdel", side_effect=ConnectionError):
            with self.assertRaises(ConnectionError):
                drain("T101", node, self.col)
        self.assertEqual(drain("T101", node, self.col), 1)
        self.assertEqual(self.col.count_documents({}), 1)
        self.assertEqual(node.xlen("wind:pending:T101"), 0)

    def test_validation(self):
        msg = self.send("T102")
        with self.assertRaises(ValueError):
            parse(msg.payload, TOPIC + "T101")
        msg.payload = b"bad json"
        on_message(None, self.nodes, msg)
        self.assertEqual(self.nodes["T102"].xlen("wind:pending:T102"), 1)
        data = generate_message("T102", 2)
        data["data"]["Power (kW)"] = float("nan")
        self.assertIsNone(parse(json.dumps(data), msg.topic)["power"])

    def test_dashboard(self):
        from streamlit.testing.v1 import AppTest
        for t, node in self.nodes.items():
            self.send(t)
            self.assertEqual(drain(t, node, self.col), 1)
        self.col.delete_many({"turbine_id": "T103"})
        with patch("pymongo.MongoClient", return_value=self.db):
            app = AppTest.from_file("dashboard.py").run(timeout=20)
            self.assertFalse(app.exception)
