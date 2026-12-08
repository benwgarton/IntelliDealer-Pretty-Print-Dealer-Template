"""Choose a physical dealer printer from catalog, shelf and optional queue evidence."""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from typing import Any

from .pages import Label

_BRANCH = re.compile(r"(?!00)\d{2}")
_NOT_A_BIN = {"", "NOBIN", "N0BIN", "NONE"}


class Held(ValueError):
    """A label that must not print until a person or better data places it.
    `candidates` are the stores a person could choose between, if any."""

    def __init__(self, reason: str, candidates: Sequence[str] = ()) -> None:
        super().__init__(reason)
        self.candidates = list(candidates)


def branch_code(value: Any) -> str:
    """'7', 7 or '07' -> '07'; '' for anything that is not a store number."""
    text = str(value if value is not None else "").strip()
    if text.isdigit() and len(text) <= 2:
        text = text.zfill(2)
    return text if _BRANCH.fullmatch(text) else ""


def bin_key(value: Any) -> str:
    """How two bins are compared: upper case, outer and doubled spaces gone."""
    return " ".join(str(value or "").upper().split())


def real_bin(key: str) -> bool:
    """False for CDK's ways of saying a part has no bin ('NO BIN', 'NOBIN', 'N0 BIN')."""
    return re.sub(r"[^A-Z0-9]", "", key) not in _NOT_A_BIN


def printer_for(printers, branch: str, purpose: str) -> str:
    """The queue of the Zebra that prints `purpose` labels at `branch`."""
    queue = printers.get(branch, {}).get(purpose)
    if not queue:
        raise Held(f"no label printer is approved for {purpose} labels at store {branch}")
    return queue


@dataclass(frozen=True)
class Spool:
    """What the matched CDK spool record says about a page."""
    requester: str = ""       # the CDK login that printed it
    requested: str = ""       # the branch on the request, when CDK supplied one
    home: str = ""            # the requester's home store
    problem: str = ""         # why the records for this page could not be used


def usable_spools(doc: Mapping[str, Any] | None, capture_id: str, intake_queue: str) -> tuple[list[dict[str, Any]], int]:
    """(the records of the intake queue for this capture, how many were left out).
    Records of another queue are never matched, whatever their digest."""
    if not doc:
        return [], 0
    if doc.get("capture_id") != capture_id:
        raise ValueError("spool metadata belongs to another capture")
    keep: list[dict[str, Any]] = []
    left_out = 0
    for record in doc.get("spools") or []:
        if not isinstance(record, dict):
            left_out += 1
            continue
        queue = str(record.get("queue") or str(record.get("spool_id") or "").split("/")[0])
        if queue and queue == intake_queue:
            keep.append(record)
        else:
            left_out += 1
    return keep, left_out


def _spool(label: Label, records: Sequence[Mapping[str, Any]], occurrences: int,
           homes: Mapping[str, Any]) -> Spool:
    mine = [r for r in records if r.get("digest") == label.digest]
    if not mine:
        return Spool()
    if occurrences != 1 or len(mine) != 1:
        return Spool(problem="more than one label or spool record has this exact content")
    record = mine[0]
    user = str(record.get("user") or "").strip()
    if not user or not record.get("spool_id"):
        return Spool(problem="the spool record has no requester or no spool identity")
    return Spool(requester=user, requested=branch_code(record.get("request_branch")),
                 home=branch_code(record.get("home_branch") or homes.get(user)))


def _bin_stores(label: Label, rows: Sequence[Mapping[str, Any]]) -> tuple[list[str], list[str]]:
    """(stores that have the part, stores where the label's bin is its bin)."""
    stores = sorted({b for b in (branch_code(r.get("branch")) for r in rows) if b})
    want = bin_key(label.bin)
    if not (want and real_bin(want)):
        return stores, []
    return stores, sorted({branch_code(r.get("branch")) for r in rows
                           if bin_key(r.get("bin")) == want} - {""})


def _part_store(label: Label, rows: Sequence[Mapping[str, Any]], spool: Spool,
                stale: str = "") -> tuple[str, str]:
    stores, match = _bin_stores(label, rows)
    if stale:
        if spool.requested:
            return spool.requested, "spool record's branch"
        raise Held(stale, stores)
    if not stores:
        raise Held("the part is not in the parts file")
    want = bin_key(label.bin)
    if want and real_bin(want):
        if not match:
            raise Held(f"bin {want} is not this part's bin at any store in the parts file "
                       "(the file can be older than the bin)", stores)
        if spool.requested and spool.requested not in match:
            raise Held(f"the bin says store {', '.join(match)}; the CDK spool record says "
                       f"store {spool.requested}", sorted({*match, spool.requested}))
        if len(match) == 1:
            return match[0], "bin"
        pick = spool.requested or spool.home
        if pick in match:
            return pick, ("bin and the spool record's branch" if spool.requested
                          else "bin and the requester's home store")
        raise Held(f"bin {want} is this part's bin at {len(match)} stores", match)
    if spool.requested:
        return spool.requested, "spool record's branch"
    if spool.home:
        return spool.home, "requester's home store"
    raise Held(spool.problem or "the label carries no bin, and no spool record names who printed it",
               stores)


def _machine_store(label: Label, rows: Sequence[Mapping[str, Any]]) -> tuple[str, str]:
    if len(rows) != 1:
        raise Held("the stock number is not in the equipment listing" if not rows
                   else "more than one unit has this stock number")
    on_file = str(rows[0].get("serial") or "").strip().upper()
    if label.serial and on_file != label.serial.strip().upper():
        raise Held("the serial on the label differs from the equipment listing")
    branch = branch_code(rows[0].get("branch"))
    if not branch:
        raise Held("the unit has no store in the equipment listing")
    return branch, "equipment listing"


def review(entries: Iterable[Label | str], *, printers: Mapping[str, Mapping[str, str]],
           shelves: Mapping[str, Sequence[Mapping[str, Any]]],
           machines: Mapping[str, Sequence[Mapping[str, Any]]],
           spools: Sequence[Mapping[str, Any]] = (),
           homes: Mapping[str, Any] | None = None,
           store_names: Mapping[str, str] | None = None,
           stale: str = "") -> list[dict[str, Any]]:
    entries = list(entries)
    counts = Counter(e.digest for e in entries if isinstance(e, Label))
    names = store_names or {}
    out: list[dict[str, Any]] = []
    for number, entry in enumerate(entries, 1):
        if not isinstance(entry, Label):
            out.append({"page": number, "held": str(entry), "candidates": []})
            continue
        result: dict[str, Any] = {"page": number, **asdict(entry), "requester": ""}
        try:
            if entry.kind == "equipment":
                units = machines.get(entry.item, ())
                result["evidence"] = {"listing_stores": sorted(
                    {b for b in (branch_code(u.get("branch")) for u in units) if b})}
                branch, basis = _machine_store(entry, units)
            else:
                rows = shelves.get(entry.item, ())
                spool = _spool(entry, spools, counts[entry.digest], homes or {})
                part_stores, bin_stores = _bin_stores(entry, rows)
                result["requester"] = spool.requester
                result["evidence"] = {
                    "part_stores": part_stores, "bin_stores": bin_stores,
                    "request_branch": spool.requested, "home_branch": spool.home,
                    "spool_problem": spool.problem}
                branch, basis = _part_store(entry, rows, spool, stale)
            result.update(branch=branch, store=names.get(branch, f"store {branch}"), basis=basis,
                          purpose=entry.kind, printer=printer_for(printers, branch, entry.kind))
        except Held as e:
            for key in ("branch", "store", "basis", "purpose", "printer"):
                result.pop(key, None)
            result.update(held=str(e), candidates=e.candidates)
        out.append(result)
    return out
