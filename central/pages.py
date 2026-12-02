"""Parse the qualified IntelliDealer form-feed and ZPL layouts."""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

MAX_CAPTURE = 1024 * 1024

_CURSOR = b"\x1b&a+00006H"
_BARCODE = re.compile(rb"\^B3N,N,70,N,N(?:\^BY2,2\.9,70)?\^FD([^\^\r\n]+)\^FS")
_COPIES = re.compile(rb"\^PQ([1-9][0-9]{0,2}),0,1,Y\^XZ")
_EQUIPMENT = b"^FT35,62^A0N,34,33^FH\\^FD"
_PART = b"^FT32,120^A0N,25,24^FH\\^FD"
_SERIAL = re.compile(rb"\^FT39,148\^A0N,20,19\^FH\\\^FD([^\^\r\n]*)\^FS")
_BIN = re.compile(rb"\^FT32,192\^A0N,25,24\^FH\\\^FD([^\^\r\n]*)\^FS")
_DESCRIPTION = re.compile(rb"\^FT32,156\^A0N,25,24\^FH\\\^FD([^\^\r\n]*)\^FS")
_TRAILER = re.compile(rb"(?:(?:\x1bE)|[\r\n\t ])*")
# The identifiers the label worker accepts (queue_store.validate_label).
_ITEM = {"parts": re.compile(r"[0-9A-Z. $/+%\-]{1,80}"),
         "equipment": re.compile(r"[A-Za-z0-9][A-Za-z0-9_\-]{0,63}")}
_HEX = re.compile(r"\\([0-9A-Fa-f]{2})")


class Unreadable(ValueError):
    """A page that is not one label this module knows how to read."""


@dataclass(frozen=True)
class Label:
    kind: str               # 'parts' or 'equipment'
    item: str               # part number or stock number, as barcoded
    copies: int
    serial: str             # equipment: the machine serial printed, '' when none
    digest: str             # SHA-256 of the normalized ZPL (route_capture's digest)
    bin: str = ""           # parts: the bin printed, '' when the label carries none
    description: str = ""


def _text(raw: bytes) -> str:
    """A field's text. `^FH\\` makes `\\xx` a hex escape; anything outside
    printable ASCII is dropped rather than guessed at."""
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as e:
        raise Unreadable("a field is not plain text") from e
    text = _HEX.sub(lambda m: chr(int(m.group(1), 16)), text)
    return "".join(c for c in text if " " <= c <= "~").strip()


def _one(pattern: re.Pattern[bytes], source: bytes, what: str) -> str:
    found = pattern.findall(source)
    if len(found) > 1:
        raise Unreadable(f"more than one {what} on the label")
    return _text(found[0]) if found else ""


def parse_page(page: bytes) -> Label:
    if page.count(b"^XA") != 1 or page.count(b"^XZ") != 1:
        raise Unreadable("not one complete label")
    body = page[page.index(b"^XA"):page.index(b"^XZ") + 3].replace(_CURSOR, b"")
    lines = [line for line in body.splitlines() if line]
    source = b"\n".join(lines)
    barcode = _BARCODE.findall(source)
    copies = _COPIES.findall(source)
    if len(barcode) != 1 or len(copies) != 1 or source.count(b"^PQ") != 1:
        raise Unreadable("barcode or copy count is missing or repeated")
    heads = [line for line in lines if line.startswith((_EQUIPMENT, _PART))]
    if len(heads) != 1:
        raise Unreadable("not a CDK parts or equipment label layout")
    kind = "equipment" if heads[0].startswith(_EQUIPMENT) else "parts"
    if heads[0] != (_EQUIPMENT if kind == "equipment" else _PART) + barcode[0] + b"^FS":
        raise Unreadable("printed identifier and barcode differ")
    try:
        item = barcode[0].decode("ascii")
    except UnicodeDecodeError as e:
        raise Unreadable("identifier is not plain text") from e
    if not _ITEM[kind].fullmatch(item) or item != item.strip():
        raise Unreadable("identifier is not a part or stock number")
    return Label(
        kind=kind, item=item, copies=int(copies[0]),
        serial=_one(_SERIAL, source, "serial") if kind == "equipment" else "",
        digest=hashlib.sha256(source).hexdigest(),
        bin=_one(_BIN, source, "bin") if kind == "parts" else "",
        description=_one(_DESCRIPTION, source, "description")[:60] if kind == "parts" else "")


def pages(raw: bytes) -> list[Label | str]:
    """Every page of a capture, in order: a Label, or why the page cannot be
    read. A page that cannot be read is held; it never stops the others."""
    if not 0 < len(raw) <= MAX_CAPTURE:
        raise ValueError("capture is empty or over 1 MiB")
    entries = raw.split(b"\x0c")
    if entries and _TRAILER.fullmatch(entries[-1]):
        entries.pop()
    out: list[Label | str] = []
    for page in entries:
        try:
            out.append(parse_page(page))
        except Unreadable as e:
            out.append(str(e))
    return out


__all__ = ["MAX_CAPTURE", "Label", "Unreadable", "pages", "parse_page"]
