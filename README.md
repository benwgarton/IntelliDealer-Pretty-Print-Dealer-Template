# IntelliDealer Pretty Print

One shared IntelliDealer printer can serve several branches. A small wired Linux receiver accepts CDK’s original label. A central worker reads the item from each page, looks it up in the dealer’s inventory, renders a new label, and sends it to the physical Zebra assigned to that branch and label type.

```mermaid
flowchart LR
  CDK["Employee selects shared CDK queue"] --> NAT["CDK-assigned NAT address"]
  NAT --> R["Wired receiver on translated local IP"]
  R --> F["Private store of original labels"]
  W["Central worker"] -->|SFTP pickup| F
  W -->|read-only lookup| I["Dealer catalog and optional queue metadata"]
  W --> B{"One verified destination?"}
  B -->|yes| P["Render then send to branch Zebra"]
  B -->|no| H["Hold page with reason"]
```

[How a label flows](docs/flow.md) draws the same job for a dealership with one store and for one with several, and shows how each page finds its printer.

## What changes on the label

<table>
<tr><th></th><th>CDK's own label</th><th>The label the worker draws</th></tr>
<tr><th>Parts</th>
<td><img src="docs/images/before-parts.png" width="360" alt="CDK parts label: barcode, part number DEMO-1, a short description, bin DEMO-A and the price $22.50"></td>
<td><img src="docs/images/after-parts.png" width="360" alt="New parts label: maker, large part number DEMO-1, store North and bin DEMO-A, cross-reference ALT-DEMO at $30.00, dealer name, price $22.50 with its month, and a full-width barcode"></td></tr>
<tr><th>Wholegoods</th>
<td><img src="docs/images/before-wholegoods.png" width="360" alt="CDK wholegoods label: stock number 000DEMO with its barcode, model, serial number and a one-line description"></td>
<td><img src="docs/images/after-wholegoods.png" width="360" alt="New wholegoods label: make and model, package MSRP $13,250, machine stock 000DEMO, serial, attachment stock numbers, dealer name and a QR code to the unit's web page"></td></tr>
</table>

The employee prints the same way as before. The parts label gains the manufacturer, the store and bin, a cross-reference with its own price or the machine the part fits, and the month beside the price. The wholegoods label gains the package price with its listed attachments and a QR code to that unit's page on the dealer's website. Both carry the dealer's name or logo.

All four pictures use the fictional example data. The two on the right are the proofs the quick start below produces. The two on the left are redrawn from the print data CDK sends for its standard parts and wholegoods label forms, so their type is close to the printer's built-in font and not identical.

## Try a mixed job locally

Requires Python 3.10 or newer. These examples use fictional inputs and produce two single-copy ZPL proofs. You can run routing tests without installing the browser.

```sh
python3 -m unittest discover -s tests -v
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python -m playwright install chromium
mkdir -p private
python examples/make_capture.py > private/demo.prn
python -m central.proof private/demo.prn --site examples/site.json --catalog examples/catalog.json
python -m central.proof private/demo.prn --site examples/site.json --catalog examples/catalog.json --page 1 --out private/parts.zpl
python -m central.proof private/demo.prn --site examples/site.json --catalog examples/catalog.json --page 2 --out private/package.zpl
```

Page 1 resolves to the North counter using part and bin and asks for two copies. Page 2 resolves to South Sales using the machine’s inventory branch. Its package MSRP is $13,250 including the listed attachment. Page 3 stays held because it has neither a bin nor matching requester evidence. A proof always contains one copy. Supervised delivery applies the original page quantity once. Proof output paths must be new.

## Commission a dealership

1. Get the support-assigned NAT destination, its translated receiver address, source addresses and writer protocol. Install the receiver on that wired subnet. [Receiver and CDK instructions](docs/receiver.md)
2. Establish key-only transfer and the business-hours pickup schedule. Supply current catalog records, the store-to-printer map, and any approved spool lookup. [Central worker and data contract](docs/central.md)
3. Verify one mixed capture locally, run the branch and barcode trials, then enable supervised delivery. [Acceptance and recovery](docs/trial.md)

The repository includes the Linux receiver, read-only printer status, SFTP configuration, pickup script, routing engine, neutral label artwork, proof renderer and a one-page delivery command with a durable duplicate-send guard. Each dealer supplies its CDK access, network assignments, private data adapter, physical printer addresses, and artwork. Continuous pickup only imports files. Physical delivery is an explicit, separate operation.

Use **Use this template** to create your own private repository. Keep live configuration, keys, catalog exports, spool files and delivery receipts in private runtime storage outside source control. The examples have no printer endpoints. Third-party font and barcode notices are in `assets/`.
