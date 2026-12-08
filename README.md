# IntelliDealer Pretty Print

One shared IntelliDealer printer can serve several branches. A small wired Linux receiver accepts CDK’s original label. A central worker reads the item from each page, looks it up in the dealer’s inventory, renders a new label, and sends it to the physical Zebra assigned to that branch and label type.

This comes from one multi-store dealership's working system, called the reference dealership in these pages. The pages say CDK for the IntelliDealer system and its hosted services, as dealers do. What is in this repository sends one page at a time on an operator's command. Printing all day with nobody at the keyboard is the work of an agent, [described below](#running-it-every-day-takes-an-ai-agent).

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

The employee prints the same way as before. The parts label gains the manufacturer, the store and bin, a cross-reference with its own price or the machine the part fits, and the month beside the price. The wholegoods label gains the package price with its listed attachments and a QR code to that unit's page on the dealer's website. An attachment printed by its own stock number gets a label of its own that names the machine it is attached to and carries no price. Every label carries the dealer's name or logo.

All four pictures use the fictional example data. The two on the right are the proofs the quick start below produces. The two on the left are redrawn from the print data CDK sends for its standard parts and wholegoods label forms, so their type is close to the printer's built-in font and not identical.

## Try a mixed job locally

Requires Python 3.10 or newer. These examples use fictional inputs and produce three single-copy ZPL proofs. You can run routing tests without installing the browser.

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
python -m central.proof private/demo.prn --site examples/site.json --catalog examples/catalog.json --page 4 --out private/attached.zpl
```

On a Linux server with no desktop, install the browser with `python -m playwright install --with-deps chromium`.

Page 1 resolves to the North counter using part and bin and asks for two copies. Page 2 resolves to South Sales using the machine’s inventory branch. Its package MSRP is $13,250 including the listed attachment. Page 3 stays held because it has neither a bin nor matching requester evidence. Page 4 is that machine's attachment, printed by its own stock number. It goes to South Sales with its machine, names the machine it is attached to and carries no price. A proof always contains one copy. Supervised delivery applies the original page quantity once. Proof output paths must be new.

## Commission a dealership

1. Get the support-assigned NAT destination, its translated receiver address, source addresses and writer protocol. Install the receiver on that wired subnet. [Receiver and CDK instructions](docs/receiver.md)
2. Establish key-only transfer and the business-hours pickup schedule. Supply current catalog records, the store-to-printer map, and any approved spool lookup. [Central worker and data contract](docs/central.md)
3. Verify one mixed capture locally, run the branch and barcode trials, then enable supervised delivery. [Acceptance and recovery](docs/trial.md)

The parser reads the parts and wholegoods label forms the reference dealership prints, as they arrive in ZPL (`central/pages.py`). If your forms differ, every page is held as an unknown layout until you adapt the patterns in that file. Each new label is a picture 559 dots wide and 266 high, drawn for a 203 dpi Zebra.

The repository includes the Linux receiver, read-only printer status, SFTP configuration, pickup script, routing engine, neutral label artwork, proof renderer and a one-page delivery command with a durable duplicate-send guard. Each dealer supplies its CDK access, network assignments, private data adapter, physical printer addresses, and artwork. Continuous pickup only imports files. Physical delivery is an explicit, separate operation.

Use **Use this template** to create your own private repository. Keep live configuration, keys, catalog exports, spool files and delivery receipts in private runtime storage outside source control. The examples have no printer endpoints. Third-party font and barcode notices are in `assets/`.

## Build your label data from Data Miner files

The worker never asks CDK about an item while a label is waiting. It reads a private catalog snapshot that your dealership builds ahead of time. The recommended source is IntelliDealer's Data Miner: schedule the exports your dealership already has, load them into a database you own, and have your adapter write the snapshot from there. A slow or signed-out CDK session then cannot stop a printer.

[Build the snapshot from Data Miner files](docs/central.md#build-the-snapshot-from-data-miner-files) lists which file feeds which label field and what the reference dealership learned doing it.

## Known limits, and questions for other dealers

A shared queue does not tell the worker who printed a label or at which store, so a parts label is placed by the bin printed on it. A bin given the same day is not in the morning's data yet, and that label is held. [Known limits and open questions](docs/limits.md) says what the reference dealership does about it and lists what would fix it at the source. If your dealership or CDK has an answer, please open an issue.

## Running it every day takes an AI agent

This repository stops at a supervised send of one page, on purpose. Nothing in it decides by itself to put paper through a printer. Printing all day without an operator still needs someone to release each page that qualifies, tell a person when a page is held and why, clear the receiver before it fills, keep the data fresh and notice a label that is stuck.

That is the work of an AI agent, and at the reference dealership it is done by Dolly. A dealership adopting this should plan for an AI agent of its own, or ask Ben Garton about Dolly. [Unattended running takes an AI agent](docs/central.md#unattended-running-takes-an-ai-agent) lists the duties.

## About Dolly

Dolly (Dealership Optimization Layer) is an AI agent developed by Ben Garton. This label system is one of the jobs Dolly runs, which is why the receiver's printer status identifies itself as Dolly Print. Contact Ben Garton for details or inquiries by opening an issue on this repository.

## Why this is shared

This is free. One dealership built it for its own parts counters and sales lots, and it is shared so that other dealers do not have to pay for it or start from nothing.

It is also an example of a larger point. Once a dealership holds its own copy of its data, a problem like this one stops needing a vendor. That is the idea behind the Off-Highway Data Alliance (OHDA), a dealer-governed effort to set open standards for the off-highway equipment industry. If this repository saves your counter time, that is the case for contributing to OHDA: bring back what you learn here, such as a parser for your label forms, a data adapter or a fix, and help set the standards the next shared tool is built on. To send a change back, fork this repository and open a pull request. Contact Ben Garton to take part.

## License

Copyright 2026 Ben Garton. Free to use, change and share under the [Apache License 2.0](LICENSE). It is provided as is, with no warranty, and its contributors are not liable for how it is used. Anything you contribute back comes under the same license. Test every label against your own data before it reaches a shelf or a customer.

This project is independent. It is not affiliated with, endorsed by or supported by CDK Global, VitalEdge Technologies or Zebra Technologies. IntelliDealer, CDK, VitalEdge and Zebra are trademarks of their respective owners.

The font and the barcode code in `assets/` keep their own licenses, listed in [NOTICE](NOTICE).
