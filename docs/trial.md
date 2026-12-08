# Branch acceptance and recovery

Record each trial in private runtime storage. Capture ID, page number, copy count, routing evidence, expected store/printer, socket outcome and paper confirmation let the next operator trace one label through the system.

| Trial | Acceptance |
|---|---|
| Receiver reboot in closet | Wired address and return route survive reboot. After disk unlock, the RAW socket, read-only status service and file transfer run with the desktop logged out. |
| CDK writer handshake | Writer reaches the assigned NAT destination. On the receiver’s wired interface, observe the expected source requesting status or RAW. Intake reports ready with capacity available, and a fault when intake is unavailable. |
| One label through CDK | An employee selects the shared CDK printer. A complete original appears under Ready, then the next business-hours pickup creates the matching central original and SHA-256 receipt. |
| Parts and wholegoods | One part with a unique bin routes to its counter. A unit whose inventory branch differs from the employee’s branch goes to the unit’s branch. A missing/shared bin without usable spool evidence holds. |
| Mixed batch and copies | Confirm each page separately. One deliberate two-copy page produces two physical labels and a second pickup produces zero extra copies. |
| Physical output at every branch | Commission a single framed alignment proof labeled with the branch and printer ID. Confirm all four corners, left/right margins and legible small type. Scan the Code 39 on a real parts sample and the unit-specific QR on a wholegoods sample. Verify the package amount against the dealer website. |
| Interrupted transfer or send | A transfer retry keeps one original. An interrupted send is recorded as uncertain. The operator inspects the Zebra before authorizing a new request. |

For a framed alignment test the following one-copy ZPL example is for the reference 559 × 266 dot canvas. Replace NORTH DEMO with the expected store and physical printer ID using simple letters and digits. Send only this operator-authored proof through an approved physical queue. Retain any printer-specific offset privately.

```text
^XA^PW559^LL266^FO12,12^GB535,242,3^FS^FO35,50^A0N,32,32^FDNORTH DEMO^FS
^FO35,110^A0N,24,24^FDVerify all four corners^FS^PQ1^XZ
```

## Where a job stopped

| Observation | Check next |
|---|---|
| CDK shows Message Waiting, no packets at receiver | Verify the queue’s assigned NAT address, translated LAN target, branch/VLAN, route and whether the writer is retrying. Coordinate one retry of an existing job. |
| Status traffic arrives, zero original files | Verify source-restricted SNMP view/community, model/idle responses, RAW source and listener, spool capacity and any pending forms message. Inspect metadata on the specific interface and ports. |
| Ready contains an original, central host has none | Check schedule/timezone, VPN reachability from the central host, transfer key and pinned host key, chroot permissions and collector exit status. |
| Central original exists, no routed page | Open the routing report. Check the label layout in `central/pages.py`, inventory freshness, exact stock/serial, part and bin, optional spool match and branch map. |
| Page is routed, no paper | Confirm delivery was explicitly enabled for this page, check the central ledger, the assigned output device, and branch paper/ribbon status. A captured or rendered job has not yet been sent. |
| Wrong site or poor physical output | Suspend delivery to that destination. Confirm the physical address and local branch evidence; verify stock size, DPI and offsets with a single framed proof. |

To pause release, stop any delivery scheduler. Pause the collector separately if required. Keep private originals, matched receipts and the delivery ledger for reconciliation. On a full cutover rollback, use the previously recorded working CDK queue with the network owner. Confirm whether it has pending copies before restarting the writer. Monitor disk usage: the receiver stops admitting jobs at its bounded file/size/free-space limits. Archive verified originals and define a dealer-approved retention period for captures, receipts and employee metadata.
