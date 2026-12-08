import json
import socket
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from central.proof import fields, qualify
from central.send import send_once
from examples.make_capture import page
from receiver.capture import ZT220Preamble, save_original
from receiver.printer_status import entries

ROOT = Path(__file__).resolve().parents[1]
class Workflow(unittest.TestCase):
    def setUp(self):
        self.site, self.data = [json.loads((ROOT / "examples" / f).read_text())
                                for f in ("site.json", "catalog.json")]
        self.parts = page(True, "DEMO-1", "DEMO-A", 2)
        self.unit = page(False, "000DEMO", "DEMO-SN", 1)

    def route(self, raw):
        return qualify(raw, self.site, self.data, "synthetic")

    def test_capture_route_and_copy_counts(self):
        raw = b"\f".join((self.parts, self.unit, page(True, "DEMO-1", "", 1)))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            (path / "Ready").mkdir()
            uid = save_original(path, raw)
            rows = self.route((path / "Ready" / (uid + ".prn")).read_bytes())
        self.assertEqual([(r.get("printer"), r["copies"]) for r in rows],
                         [("NORTH-COUNTER", 2), ("SOUTH-SALES", 1), (None, 1)])
        self.assertEqual(fields(rows[0], self.site, self.data)["xrefPrice"], "30.00")
        self.assertEqual(fields(rows[1], self.site, self.data)["attachments"][0]["stock"], "ATT-DEMO")

    def test_attached_unit_names_its_machine_and_carries_no_price(self):
        row, = self.route(page(False, "ATT-DEMO", "ATT-SN", 1))
        self.assertEqual(row["printer"], "SOUTH-SALES")
        label = fields(row, self.site, self.data)
        self.assertEqual((label["attachedTo"], label["attachments"], label.get("amount")), ("000DEMO", [], None))
        # Held when the machine no longer lists it, or when the two sit at different stores.
        self.data["machines"]["000DEMO"][0]["label"]["attachments"] = []
        with self.assertRaises(ValueError):
            fields(row, self.site, self.data)
        self.data["machines"]["000DEMO"][0]["label"]["attachments"] = [{"stock": "ATT-DEMO", "amount": "1250.00"}]
        self.data["machines"]["000DEMO"][0]["branch"] = "41"
        with self.assertRaises(ValueError):
            fields(row, self.site, self.data)

    def test_unqualified_forms_and_routes(self):
        self.assertIn("held", self.route(self.parts.replace(b"^PQ2", b"^PQ0"))[0])
        self.assertIn("held", self.route(self.unit.replace(b"DEMO-SN", b"WRONG"))[0])
        self.data["shelves"]["DEMO-1"][1]["bin"] = "DEMO-A"
        self.assertIn("held", self.route(self.parts)[0])
        self.data["shelves_current"] = False
        self.assertIn("held", self.route(self.parts)[0])

    def test_queue_scoped_spool(self):
        raw = page(True, "DEMO-1", "", 1)
        record = {"queue":"OTHER", "spool_id":"fixture", "user":"demo", "request_branch":"42",
                  "digest":self.route(raw)[0]["digest"]}
        self.data["spool"] = {"capture_id":"synthetic", "spools":[record]}
        self.assertIn("held", self.route(raw)[0])
        record["queue"] = self.site["intake_queue"]
        self.assertEqual(self.route(raw)[0]["printer"], "SOUTH-PARTS")
        self.assertTrue(all("held" in r for r in self.route(raw + b"\f" + raw)))

    def test_status_and_original(self):
        replies, probe = [], ZT220Preamble()
        raw = bytearray(b"~HI\r\n" + self.parts)
        probe.consume(raw, replies.append)
        self.assertIn(b"ZT220", replies[0])
        self.assertEqual(raw, self.parts)
        self.assertNotEqual(entries("host", True), entries("host", False))

    def test_uncertain_send_is_held_across_retry(self):
        db = sqlite3.connect(":memory:")
        args = (db, ("fixture", 1), "digest", "DEMO", 2, b"synthetic", ("localhost", 9100))
        with patch.object(socket, "create_connection") as connect:
            connect.return_value.__enter__.return_value.sendall.side_effect = OSError("lost link")
            with self.assertRaises(OSError):
                send_once(*args)
            self.assertEqual(db.execute("SELECT state FROM deliveries").fetchone(), ("uncertain",))
            with self.assertRaises(ValueError):
                send_once(*args)
            self.assertEqual(connect.call_count, 1)
