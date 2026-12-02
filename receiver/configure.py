"""Create private, site-specific service files for an administrator to inspect."""
import argparse
import ipaddress
from pathlib import Path
import re
import shutil

parser = argparse.ArgumentParser(description=__doc__)
for flag in ("receiver-ipv4", "raw-source-ipv4", "status-source-ipv4", "collector-source-ipv4"):
    parser.add_argument("--" + flag, required=True, type=ipaddress.IPv4Address)
parser.add_argument("--out", required=True, type=Path)
parser.add_argument("--snmpd", default=shutil.which("snmpd"))
args = parser.parse_args()
values = vars(args)
if not args.snmpd or not re.fullmatch(r"/[\w./-]+", args.snmpd):
    parser.error("Install Net-SNMP first, or specify the absolute snmpd path on the receiver")
for name, ip in values.items():
    if isinstance(ip, ipaddress.IPv4Address) and (ip.is_unspecified or ip.is_multicast or ip.is_reserved):
        parser.error("Use exact unicast IPv4 addresses")
args.out.mkdir(mode=0o700, parents=True, exist_ok=False)
for source in sorted(Path(__file__).parent.glob("*.in")):
    def expand(match):
        return str(values[match.group(1).lower()])
    contents = re.sub(r"@([A-Z_0-9]+)@", expand, source.read_text())
    (args.out / source.stem).write_text(contents)
