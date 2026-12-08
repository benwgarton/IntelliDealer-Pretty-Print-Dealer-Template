# Central lookup, routing and delivery

## Pickup

The central worker initiates SFTP to the receiver. A direct private routed connection works. If a VPN workstation is needed, restrict it to forwarding one private TCP port from the central host to the receiver’s SFTP port. The workstation only forwards encrypted traffic. File pickup, lookup, rendering and receipts belong to the central service. The receiver has no database credentials and needs no connection back into the central host.

On the central Linux host install OpenSSH client, Python, util-linux and GNU coreutils. Create a private runtime directory owned by the worker, and copy the source to a root-owned install directory such as `/opt/dealer-print`. Install the Python dependencies and Chromium into a virtual environment accessible to the worker. Run these commands as the worker.

```sh
umask 077
export DEALER_STATE=/var/lib/dealer-worker
mkdir -p "$DEALER_STATE"
ssh-keygen -q -t ed25519 -N '' -f "$DEALER_STATE/pickup_key"
cp central/ssh_config.in "$DEALER_STATE/ssh_config"
```

Fill in the SSH template’s private host, port and absolute file paths. Protect the unattended key with the worker’s filesystem permissions. The receiver authorizes its public key for a single-purpose SFTP account. Copy the verified receiver transfer host public key through your authenticated management path. Write `dealer-receiver`, the key type and its public key on one line in the configured known-hosts file. With a TCP relay, pin the final receiver’s transfer key. Keep both private keys on their originating machines.

Prove the folder permissions before collecting CDK data. Have the receiver administrator place a short synthetic file named `transfer-check` in `Ready` readable by group `dealer-input`. From the central host use SFTP to read it, upload the same bytes to `/Receipts/transfer-check.partial`, retrieve and compare it, then delete the temporary receipt. A write into `/FromCDK` must fail. Recheck an authorized read after the failed write. Then run the collector once.

```sh
DEALER_STATE=/var/lib/dealer-worker /opt/dealer-print/central/pickup.sh
```

The collector imports complete receiver filenames to `captures/<receiver-id>.prn`, hashes the bytes, and returns an import receipt to `/Receipts`. A lock prevents concurrent polls, and a local receipt prevents repeat imports. If a transfer fails, the next poll can resume using the same ID. An import receipt proves the original is on the central host. Paper confirmation belongs to the final branch.

For the reference schedule, set the scheduler’s local timezone to the dealership’s zone. Use these in the worker’s user crontab with absolute paths. Weekday polling starts at 07:30 and ends at 16:55. Saturday polling starts at 08:00 and ends at 11:55. Captures received after the final poll wait for the next window.

```cron
DEALER_STATE=/var/lib/dealer-worker
30-59/5 7 * * 1-5 /opt/dealer-print/central/pickup.sh
*/5 8-16 * * 1-5 /opt/dealer-print/central/pickup.sh
*/5 8-11 * * 6 /opt/dealer-print/central/pickup.sh
```

## Supply private data

Use the two example JSON files as the adapter contract. They carry only what the quick start needs. A live site file also has `physical_ipv4` and `max_source_age_seconds`, and may have `logo`. A live snapshot also has `source_unix`, and may have `spool` and `homes`. What prints on a label, such as a part's `price`, sits under that row's `label`, as in the example. A receiving dealership’s agent must connect its authorized CDK export, read-only warehouse, or approved API and atomically publish a consistent private snapshot. Generate snapshots from the source, including each item’s rows across all branches. Retain leading zeros. For larger catalogs, deliver a scoped snapshot per capture, still including **all** branch matches for each captured item.

| Field | Dealer supplies |
|---|---|
| `intake_queue`, `stores`, `printers` | Shared CDK input queue ID, two-digit branch codes and names, an approved physical printer ID for each branch and each of `parts` and `equipment`. Two purposes may share one Zebra. |
| `physical_ipv4` | Private site settings mapping each approved physical printer ID to its reserved LAN address, TCP 9100. Confirm address, model and branch with a physical sample. Exclude every route back to the receiver. |
| `listing_hosts`, `dealer_name`, `timezone`, optional `logo` | Exact approved public inventory hosts, your dealer brand, IANA timezone, optional absolute path to your own PNG. |
| `machines` | Exact stock number → inventory rows with branch, serial, verified HTTPS unit URL, make, model, price basis and separately stocked included attachments. Set `listing_verified` only after checking this specific unit and URL. A unit attached to a machine also gets a row of its own, with `attachedTo` set to the machine's stock number and no `amount`. |
| `shelves` | Exact part number → one current row per branch, shelf/bin, verified manufacturer and branch retail. Include fitment or a verified alternate plus its own current retail at that branch. |
| `shelves_current`, `prices_current`, `source_unix` | Your adapter evaluates source freshness. Use the originating snapshot timestamp for `source_unix`, in Unix seconds. Set a dealer-approved `max_source_age_seconds` in the site settings. Refresh stale data before supervised sending. |
| Optional `spool` and `homes` | Read-only metadata for the shared intake queue and current receiver capture. Export only the login and branch fields necessary for routing. Keep employee and spool metadata in private storage. |

For equipment, the reference website’s normal selling basis for a new unit is CDK **MSRP with Options**. Use that value once for the machine and once per separately stocked included attachment. A base Price plus the same unit’s MSRP with Options would count the machine twice. If your website has a used-unit price basis or a base-price fallback, encode and verify that policy in your adapter and adapt the price caption for selling prices before commissioning used items. Supply decimal amounts as strings. Duplicate attachment stocks and unrenderable stock lists are rejected.

### Build the snapshot from Data Miner files

Recommended: build the snapshot from scheduled Data Miner exports, and never from live CDK screens. Data Miner is the export tool an IntelliDealer dealership already has. Schedule the files below, load each delivery into a database you own, and have your adapter publish the snapshot from that database. The worker then answers every label from your own copy.

File and field names depend on how your dealership's Data Miner queries are set up. Map your own.

| Snapshot field | Data Miner source | What to watch |
|---|---|---|
| `shelves`: part, branch, bin | Parts master (PARTMAST), one row per part per branch | Keep leading zeros in part numbers and branch codes. The description there holds 15 characters. A manufacturer's price file gives a longer one. |
| `shelves`: `price` | Parts master: list price, pricing indicator (PMPIC) and percent (PMPIP) | IntelliDealer can price a part from its list price or from dealer net: the indicator says which (L or N) and the percent is added to it. The list price alone can therefore be the wrong number to print. Work the price out inside your database and publish only the result. When the rule gives no price, print the label without one. Check the rule against a month of your own counter invoices before you print prices. |
| `shelves`: `make` | Parts vendor list | A part's manufacturer is its vendor code. That is a different key from the make code on wholegoods, so load both. |
| `shelves`: `xref`, `xrefPrice` | Parts cross-references | Use active rows in both directions and price the alternate at the same branch. |
| `machines`: stock, serial, make, model, branch | Wholegoods inventory | The parent stock number links an attachment to its machine. People print an attachment's label by its own stock number too, so give it a row with `attachedTo`: its label names the machine and carries no price, because the package price is on the machine's label. The page is held unless the machine lists that attachment and both are at the same store. A unit still on order can carry an order placeholder in place of its serial until it is received. Hold those labels. |
| `machines`: `amount`, `attachments` | Wholegoods inventory: MSRP with Options | See the price basis paragraph above. |
| `source_unix` | The time the export finished | A nightly file is up to a day old. Set `max_source_age_seconds` to match your schedule, and refresh before the counter opens. |

What the reference dealership learned:

- Prices change slowly. A parts master refreshed on weekday mornings before the counter opens has been enough for them.
- Bins do not wait. Staff give a part its bin and print its label a minute later, and that label is held until the data catches up. [Known limits and open questions](limits.md) says what the reference dealership does about it.
- One Data Miner sign-in runs one export at a time. Give each export its own slot so two never overlap.
- Most held parts labels are parts printed without a bin. Train staff to select **Bin** before blaming the data.
- Cost and dealer net never belong in the snapshot or on a label.

## Route per page

One connection can contain multiple employees’ jobs, different branches, different label types and different copy quantities. The parser splits on form feeds, checks that the printed item agrees with its barcode, validates the CDK page layout and reads its quantity. The SHA-256 page fingerprint uses normalized ZPL. Delivery identity uses the receiver ID and page number so two intentional identical labels remain separate.

- **Wholegoods.** Require exactly one stock record. Check the serial when present on the label. Route using the machine’s inventory branch and its configured equipment printer. Build a signed-off package from the inventory records and verified listing URL.
- **Parts.** Ask staff to select **Bin** when printing. Match the exact part number and normalized bin across stores. One current match selects the branch’s parts Zebra. The employee name is optional for this path. Measure coverage on your own shelves.
- **Ambiguity.** For a shared bin, a matching spool request branch or verified requester home branch must identify one of the matching stores. For a missing bin, a uniquely matched spool can identify the branch. Conflicting explicit branch evidence, unknown parts/bins and missing printer assignments are held. Stale shelf data cannot establish a destination from bin alone.
- **Spool matching.** Supply `spool.capture_id` equal to the captured file stem and `spool.spools[]` with `queue`, unique `spool_id`, normalized page `digest`, `user`, and optional `request_branch`. `homes` maps a verified CDK login to its home branch. Repeated identical pages cannot use an ambiguous spool match. A queue-scoped read-only feed is optional and requires dealer authorization.

## Supervised delivery

Review from the repository root with the worker’s virtual environment active. Use `central.proof` as in the quick start, replacing the example capture, catalog and site settings. An operator checks the reported route and proof. For an approved send:

```sh
umask 077
python -m central.send "$CAPTURE_PATH" --page "$PAGE" --site "$SITE_CONFIG" \
  --catalog "$CATALOG_SNAPSHOT" --ledger "$DEALER_STATE/deliveries.sqlite" \
  --confirm-printer "$REVIEWED_PHYSICAL_PRINTER_ID"
```

Use a single persistent ledger on a local filesystem for all deliveries from this receiver. A connect failure before the intent is recorded can be retried. Once bytes may have reached the printer, an interruption remains **uncertain**. The same capture/page cannot be sent again through the ledger. Reconcile the physical output before any intentional new print request. A successful socket write is **sent**. An operator’s paper check supplies physical confirmation.

## Unattended running takes an AI agent

The commands above stop at a supervised send of one page. That is deliberate: nothing in this repository decides by itself to put paper through a printer. A dealership that wants labels to come out all day without an operator needs an AI agent that owns these duties every business day:

- Release each page that qualifies through the same guarded `central.send` path, with current data and an explicit list of commissioned printers.
- Tell the right person when a page is held and why. Print a held page again only on a person's word.
- Treat an uncertain send as final until someone has looked at the printer.
- Archive verified originals out of the receiver's `Ready` folder. Intake stops at 1,024 files, 128 MB or low disk space.
- Refresh the catalog snapshot on schedule and refuse to send from stale data.
- Answer "are any labels stuck?" from the receipts and the delivery ledger.

A scheduler line alone does not cover this. Most of the work is judgment about held pages and telling people what happened. At the reference dealership the agent is Dolly (Dealership Optimization Layer), an AI agent developed by Ben Garton. Build an AI agent of your own for these duties, or contact Ben Garton about Dolly.

Start with one branch and compare actual results to the evidence before expanding. Raw input and uploaded return files are never executed or forwarded verbatim by these commands.
