"""Review a capture and render a selected page from a dealer-supplied snapshot."""
import argparse
import json
import os
from pathlib import Path
import re
from urllib.parse import urlsplit

from .pages import MAX_CAPTURE, pages
from .routing import review, usable_spools

ASSETS = Path(__file__).resolve().parents[1] / "assets"


def qualify(raw, site, data, capture_id):
    spools, _ = usable_spools(data.get("spool"), capture_id, site["intake_queue"])
    stale = "" if data.get("shelves_current") is True else "shelf snapshot freshness is unverified"
    return review(pages(raw), printers=site["printers"], shelves=data["shelves"],
                  machines=data["machines"], spools=spools, homes=data.get("homes"),
                  store_names=site["stores"], stale=stale)


def fields(row, site, data):
    if "held" in row:
        raise ValueError(row["held"])
    item, branch = row["item"], row["branch"]
    if row["kind"] == "equipment":
        unit, = data["machines"][item]
        result = dict(unit["label"])
        if result.get("stock") != item or result.get("serial") != unit.get("serial"):
            raise ValueError("label stock or serial differs from inventory")
        url = urlsplit(result["url"])
        if url.scheme != "https" or url.hostname not in site["listing_hosts"] or url.username or url.password:
            raise ValueError("unit listing must be an approved dealer HTTPS URL")
        attached_to = result.get("attachedTo")
        if attached_to:
            # A unit attached to a machine prints by its own stock number and names that machine.
            # The package price stays on the machine's label, so this one carries none.
            machine = data["machines"].get(attached_to, [])
            listed = [a.get("stock") for m in machine for a in m["label"].get("attachments", [])]
            if len(machine) != 1 or machine[0].get("branch") != unit.get("branch") or item not in listed:
                raise ValueError("the attached unit and its machine do not agree in inventory")
            if result.get("amount") or result.get("attachments"):
                raise ValueError("an attached unit prints without a price or an attachment list")
            result["attachments"] = []
        if unit.get("listing_verified") is not True or not (attached_to or result.get("amount")):
            raise ValueError("confirm the exact listing and the website price basis")
    else:
        choices = [r for r in data["shelves"].get(item, []) if r["branch"] == branch]
        if len(choices) != 1 or data.get("prices_current") is not True:
            raise ValueError("need one current retail record for this part at the destination")
        shelf = choices[0]
        result = dict(shelf["label"])
        if result.get("part") != item:
            raise ValueError("part details differ from the captured identifier")
        if result.get("detail") == "xref" and not result.get("xrefPrice"):
            raise ValueError("cross-reference requires current branch retail")
        result.update(bin=shelf["bin"], store=site["stores"][branch])
    result.update(dealerName=site["dealer_name"], timeZone=site["timezone"])
    return result


def render(kind, data, logo_path=None):
    from playwright.sync_api import sync_playwright
    if kind not in ("parts", "equipment"):
        raise ValueError("unknown label type")
    origin = "http://labels.invalid/"
    names = ["Roboto.ttf", "common.js", kind + ".html", kind + ".js",
             "code39.js" if kind == "parts" else "qr.js"]
    files = {origin + name: ASSETS / name for name in names}
    if logo_path:
        files[origin + "dealer-logo.png"] = Path(logo_path)
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(executable_path=os.getenv("LABEL_CHROME") or None)
        page = browser.new_page(service_workers="block")
        def asset(route):
            path = files.get(route.request.url)
            if path:
                route.fulfill(path=path)
            else:
                route.abort()
        page.route("**/*", asset)
        page.goto(origin + kind + ".html")
        zpl = page.evaluate("fields => label(fields)", dict(data, logo=bool(logo_path))).encode("ascii")
        browser.close()
    if not re.fullmatch(rb"\^XA\n\^LH0,0\^FO0,0\^GFA,18620,18620,70,[0-9A-F]{37240}\^FS\n\^PQ1\^XZ\n", zpl):
        raise ValueError("unexpected rendered image or copy count")
    return zpl


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--site", required=True, type=Path)
    parser.add_argument("--catalog", required=True, type=Path)
    parser.add_argument("--page", type=int)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if bool(args.page is not None) != bool(args.out):
        parser.error("--page and --out are used together")
    site, data = (json.loads(path.read_text()) for path in (args.site, args.catalog))
    with args.capture.open("rb") as stream:
        rows = qualify(stream.read(MAX_CAPTURE + 1), site, data, args.capture.stem)
    print(json.dumps(rows, indent=2))
    if args.out:
        if not 1 <= args.page <= len(rows):
            parser.error("page outside capture")
        row = rows[args.page - 1]
        zpl = render(row["kind"], fields(row, site, data), site.get("logo")) if "held" not in row else None
        if zpl is None:
            parser.error(row["held"])
        with args.out.open("xb") as output:
            output.write(zpl)


if __name__ == "__main__":
    main()
