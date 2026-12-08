# How a label flows

Five pictures: what CDK does by itself, the same job at a dealership with one store, the same job across several stores, how a single page finds its printer, and one label from the employee to paper. The parts are the same in every picture. Growing from one store to several adds stores to the map and evidence to the routing. Nothing is replaced.

## Before: CDK prints its own label

```mermaid
flowchart LR
  E["Employee prints a label<br/>in IntelliDealer"] --> Q["CDK printer queue<br/>one queue per printer"]
  Q -->|"RAW 9100 through the<br/>CDK-assigned NAT address"| Z["Zebra at the counter"]
  Z --> L["CDK's own label"]
```

Each queue is one printer, so the employee chooses where the label comes out. The label carries only what CDK's form holds. [What changes on the label](../README.md#what-changes-on-the-label) shows both labels before and after.

## One store

```mermaid
flowchart TD
  subgraph HOSTED["CDK IntelliDealer, hosted"]
    E["Employee prints a parts<br/>or wholegoods label"] --> Q["Label queue"]
  end
  subgraph STORE["The store's wired network"]
    R["Receiver<br/>saves CDK's original label"]
    W["Worker<br/>reads the item, looks it up,<br/>draws the new label"]
    D[("Catalog snapshot<br/>parts, bins, prices, units")]
    PZ["Parts counter Zebra"]
    SZ["Sales Zebra<br/>may be the same printer"]
    H["Held for an operator,<br/>with the reason"]
    R -->|"SFTP pickup every<br/>5 minutes in store hours"| W
    D -.->|"read-only"| W
    W -->|"parts label"| PZ
    W -->|"wholegoods label"| SZ
    W -->|"item, bin or data<br/>not verified"| H
  end
  Q -->|"RAW 9100 through the<br/>CDK-assigned NAT address"| R
```

The CDK queue now points at the receiver in place of the Zebra. The receiver only saves what CDK sent. The worker picks the original up, reads the part number or stock number from each page, looks it up in the dealer's own catalog snapshot, draws a new label and sends it to the Zebra.

With one store there is no question of where a label belongs. The worker still checks what it is about to print: the item must be in the catalog, a unit's serial must agree, and prices must be current. A parts label printed without its bin is held even with one store, unless a spool record or the requester's home store names the store, so ask staff to select **Bin** when they print.

The receiver and the worker are two roles. The receiver holds no data credentials and never connects back to the worker. Keep them on separate hosts where you can.

## Several stores

```mermaid
flowchart TD
  subgraph HOSTED["CDK IntelliDealer, hosted"]
    E1["Employee at store A"] --> Q["One shared label queue"]
    E2["Employee at store B"] --> Q
    E3["Employee at store C"] --> Q
  end
  subgraph LANDING["Store where the NAT address lands"]
    R["Receiver<br/>saves CDK's original label"]
  end
  subgraph CENTRAL["Central host"]
    W["Worker<br/>splits the job into pages,<br/>looks up, routes, draws"]
    D[("Catalog snapshot<br/>each item's rows<br/>at every store")]
    S[("Optional spool records<br/>who printed,<br/>from which store")]
    H["Held for an operator,<br/>with the reason"]
    D -.->|"read-only"| W
    S -.->|"read-only"| W
    W -->|"no single verified store"| H
  end
  subgraph SA["Store C"]
    ZA["Counter Zebra<br/>parts and<br/>wholegoods"]
  end
  subgraph SB["Store B"]
    ZB1["Parts Zebra"]
    ZB2["Sales Zebra"]
  end
  subgraph SC["Store A"]
    ZC["Counter Zebra<br/>parts and<br/>wholegoods"]
  end
  Q -->|"RAW 9100 through the<br/>CDK-assigned NAT address"| R
  R -->|"SFTP pickup every<br/>5 minutes in store hours"| W
  W --> ZC
  W --> ZB2
  W --> ZB1
  W -->|"private network,<br/>TCP 9100"| ZA
```

Every employee selects the same CDK queue, whatever store they sit in. One receiver takes all of it, at the store where CDK's NAT address is delivered. One connection from CDK can hold several employees' jobs for different stores, so the worker splits it into pages and places each page by itself.

A label prints where the item is, which is not always where the employee is. A unit's label prints at the unit's inventory store. A parts label prints at the store whose bin is printed on it. A page that cannot be placed at exactly one store is held and never guessed.

## How one page finds its printer

```mermaid
flowchart TD
  P["One page of a capture"] --> K{"A CDK label the worker<br/>reads, and the printed<br/>item matches its barcode?"}
  K -->|"no"| H0["Hold:<br/>the page cannot be read"]:::hold
  K -->|"wholegoods"| U{"Exactly one unit has<br/>this stock number,<br/>and the serial agrees?"}
  K -->|"parts"| F{"Shelf data current?"}
  U -->|"no"| H1["Hold:<br/>no such unit, two units,<br/>or the serial differs"]:::hold
  U -->|"yes"| UB["The unit's<br/>inventory store"]:::store
  F -->|"no"| SR{"A spool record names<br/>the requesting store?"}
  SR -->|"no"| H2["Hold:<br/>shelf data is not current"]:::hold
  SR -->|"yes"| S1["That store"]:::store
  F -->|"yes"| IN{"Part is in the parts file<br/>at any store?"}
  IN -->|"no"| H3["Hold:<br/>part not in the parts file"]:::hold
  IN -->|"yes"| B{"Label carries a bin?"}
  B -->|"yes"| M{"Stores where that bin<br/>is this part's bin"}
  M -->|"none"| H4["Hold:<br/>not this part's bin<br/>at any store"]:::hold
  M -->|"one"| S2["That store"]:::store
  M -->|"several"| SP{"Spool record's store or<br/>requester's home store<br/>is one of them?"}
  SP -->|"no"| H5["Hold:<br/>the bin is shared<br/>by several stores"]:::hold
  SP -->|"yes"| S3["That store"]:::store
  B -->|"no"| SN{"Spool record's store, or<br/>requester's home store,<br/>known?"}
  SN -->|"no"| H6["Hold:<br/>no bin, and nothing<br/>names the store"]:::hold
  SN -->|"yes"| S4["That store"]:::store
  classDef hold stroke-dasharray: 5 4
  classDef store stroke-width: 3px
```

A page that reaches a store (heavy outline) goes to the Zebra approved for that store and label type, and is held if no printer is approved for it. Every hold (dashed outline) carries its reason to an operator.

The hold for a bin that is not this part's bin at any store is often a bin given that same day, after the parts file was exported. [Known limits and open questions](limits.md) covers it.

One more hold is not drawn: when the bin points to one store and a spool record names a different store, the page is held with both stores listed. The rules are in `central/routing.py`, and [Central lookup, routing and delivery](central.md) describes the evidence each one needs.

## One label, start to finish

```mermaid
sequenceDiagram
  autonumber
  participant E as Employee in IntelliDealer
  participant R as Receiver
  participant W as Worker
  participant D as Catalog snapshot
  participant Z as Store Zebra
  E->>R: Label job on the CDK queue, RAW 9100 through the NAT address
  R->>R: Save the complete original under Ready
  W->>R: Pick the original up over SFTP
  W->>R: Return an import receipt with its SHA-256
  W->>D: Look up each page's part number or stock number
  W->>W: Route each page, or hold it with the reason
  W->>W: Draw a one-copy proof of the new label
  Note over W: An operator confirms the routed printer
  W->>W: Ledger records the send as uncertain
  W->>Z: Send once with the page's copy count, TCP 9100
  W->>W: Ledger records it as sent
  Note over Z: A person confirms paper at the counter
```

Each step leaves something behind: the original on the receiver, the import receipt, the routing report, the proof and the ledger row. When a label does not come out, [Where a job stopped](trial.md#where-a-job-stopped) says what to check for the step it reached.

## From one store to several

| | One store | Several stores |
|---|---|---|
| CDK queue | One label queue that points at the receiver | One shared queue that every branch can select |
| Receiver | On the store's wired network | Still one, at the store where CDK's NAT address is delivered |
| Worker | Any host that reaches the receiver's SFTP port and the Zebra | A central host that also reaches every branch's Zebra on TCP 9100 over the private network |
| `stores` and `printers` in the site settings | One store | One entry per branch. Parts and wholegoods may share a Zebra or have one each |
| `physical_ipv4` | The store's Zebra or two | Every approved Zebra, each confirmed with a physical sample at its branch |
| Catalog snapshot | That store's shelves and units | Every item's rows across all branches, so a shared part or bin is seen as shared |
| What places a page | Nothing to choose: the checks are on the item | The unit's inventory store, the bin on a parts label, then spool or home-store evidence when a bin is shared or missing |
| Spool records and home stores | Only needed for a parts label printed without its bin | Worth supplying: they settle shared and missing bins |
| Commissioning | One alignment proof, one parts and one wholegoods sample | The same at every branch, plus the mixed-batch and other-branch trials in [Branch acceptance and recovery](trial.md) |

Start with one store even when you have several. Add a branch by adding its entries to the site settings, proving its Zebra with one framed alignment label, and comparing what printed with the routing evidence before you add the next.
