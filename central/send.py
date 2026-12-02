"""Send one reviewed page once to its configured physical destination."""
import argparse
import hashlib
import ipaddress
import json
from pathlib import Path
import socket
import sqlite3
import time

from .pages import MAX_CAPTURE
from .proof import fields, qualify, render


def send_once(db, identity, digest, printer, copies, payload, endpoint):
    # The intent is durable before the first byte can leave. A crash or partial
    # write requires checking paper. An operator can identify it by capture/page.
    db.execute("""CREATE TABLE IF NOT EXISTS deliveries (
        capture TEXT, page INTEGER, digest TEXT, printer TEXT, copies INTEGER,
        state TEXT, PRIMARY KEY (capture,page))""")
    if db.execute("SELECT 1 FROM deliveries WHERE capture=? AND page=?", identity).fetchone():
        raise ValueError("an existing delivery needs its receipt checked before any reprint")
    with socket.create_connection(endpoint, timeout=8) as conn:
        with db:
            db.execute("INSERT INTO deliveries VALUES (?,?,?,?,?,?)",
                       (*identity, digest, printer, copies, "uncertain"))
        conn.settimeout(15)
        conn.sendall(payload)
        with db:
            db.execute("UPDATE deliveries SET state='sent' WHERE capture=? AND page=?", identity)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--site", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--page", type=int, required=True)
    parser.add_argument("--confirm-printer", required=True)
    args = parser.parse_args()
    site, catalog = (json.loads(p.read_text()) for p in (args.site, args.catalog))
    with args.capture.open("rb") as f:
        raw = f.read(MAX_CAPTURE + 1)
    rows = qualify(raw, site, catalog, args.capture.stem)
    if not 1 <= args.page <= len(rows):
        parser.error("page outside capture")
    row = rows[args.page - 1]
    if "held" in row:
        parser.error(row["held"])
    printer = row["printer"]
    if printer != args.confirm_printer or printer == site["intake_queue"]:
        parser.error("confirm the routed physical printer")
    # The private snapshot producer stamps a consistent read with its source time.
    age = time.time() - float(catalog["source_unix"])
    if not 0 <= age <= float(site["max_source_age_seconds"]):
        parser.error("refresh the inventory and prices before sending")
    host = ipaddress.IPv4Address(site["physical_ipv4"][printer])
    if host.is_unspecified or host.is_multicast or host.is_reserved:
        parser.error("expected one verified physical Zebra address")
    proof = render(row["kind"], fields(row, site, catalog), site.get("logo"))
    copies = row["copies"]
    payload = proof.replace(b"^PQ1^XZ", f"^PQ{copies}^XZ".encode("ascii"))
    with sqlite3.connect(args.ledger) as db:
        send_once(db, (args.capture.stem, args.page), hashlib.sha256(raw).hexdigest(),
                  printer, copies, payload, (str(host), 9100))
    print(f"Sent {copies} copies to {printer}. Confirm paper at the counter.")


if __name__ == "__main__":
    main()
