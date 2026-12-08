# Known limits and open questions

This page says where the design runs out, what the reference dealership does about it, and what would fix it at the source. If your dealership runs IntelliDealer and has solved any of it, [tell us](#tell-us).

## The print job does not say who printed it or where

With one shared queue, the worker has to work out which store a label belongs to. The job CDK sends gives it very little to go on. At the reference dealership:

- The label data is the label and nothing else. It carries no login, no branch and no workstation.
- Every job reaches the receiver from the same address, CDK's hosted writer, whichever store the employee sits in. The employee's own computer never talks to the receiver, so the sender address cannot tell stores apart.
- One connection can hold several employees' labels for different stores.

The item on the label is therefore the only evidence. A wholegoods label is placed by the unit's inventory store. A parts label is placed by the bin printed on it, compared with the dealer's own parts data. [How one page finds its printer](flow.md#how-one-page-finds-its-printer) draws the rules.

## A bin given today is not in this morning's data

Placing a label by its bin only works when the catalog snapshot already knows that bin. The usual moment to print a parts label is right after the part gets its bin: someone receives a part, gives it a shelf in IntelliDealer and prints the label a minute later. The snapshot came from a parts master exported that morning or the night before. It does not have the new bin, so the page is held as "not this part's bin at any store".

That hold lands on exactly the labels people are standing at the printer waiting for.

The lag can be longer than it looks. When the export runs in the morning and the database loads it in the evening, the data behind a label is already a day old when the counter opens.

Wholegoods have the same lag in a smaller way. A unit received today can still show its order placeholder as its serial in the morning's file, while the label CDK sends carries the real serial. A serial corrected in CDK today is in the same position.

## What the reference dealership does

None of this needed a new Data Miner query.

1. **Read the newest export where it lies.** Once the morning's parts file is on disk, the review reads the bins of the parts on a label straight from that file and does not wait for the evening load. This covers a bin given the day before.
2. **Use the kind of bin.** Each store names its bins in its own way. When the printed bin is not the part's bin anywhere, but only one store has bins that begin the way it does, and the part is on file at that store, the page goes there. Anything else stays held. Two rules were tested before either placed a label, by replaying 53 days of past parts files. The shortcut "one store has a bin by that exact name" would have sent about one in eleven of the labels it placed to the wrong store, because stores share naming schemes. It was never put in service. The rule on the kind of bin placed about one in five of the newly binned parts and none at the wrong store. These figures come from that replay, not from labels printed. Measure both against your own bin names before you rely on either.
3. **Pull the parts master again in business hours, and only when a label is waiting.** New in December 2026. In its first days no label was waiting at a pull time, so there are no results to report yet. At set times through the day, if one of today's labels is held for its bin, the same saved export runs again. When the newer file has the bin, the page is released and prints, and the person who was told it was held is told it was placed. With no label waiting, nothing signs in to CDK.
4. **Place a unit by its stock number alone.** The serial in the morning's file can be an order placeholder, or one that has been corrected in CDK since. A serial that differs from the file no longer holds the label: the stock number names the unit, the routing record keeps both serials, and the new label prints the serial from CDK's own label. The routing in this repository still holds a serial that differs, which is the safer default. Change it only after checking how your own receiving works.

Items 1 to 3 are done by the reference dealership's agent and its data jobs. They are not in this repository. Item 4 is a rule in `central/routing.py`.

What item 3 costs. The whole parts master is several hundred thousand rows. It takes about ten minutes from sign-in to a finished file when it runs early in the morning, and its midday timing has not been measured yet. A held label waits for the next pull, which can be two hours away. One Data Miner sign-in runs one export at a time, so the pull waits its turn behind other exports and holds up a person using Data Miner on the same sign-in. A label printed after the day's last pull stays held until an operator releases it.

## What would fix it at the source

These are open questions. Any one of them would take the guessing out, and none has been proven at the reference dealership.

| Idea | What it would give | What is not known |
|---|---|---|
| A queue for each store, all delivered to the one receiver | The queue a job arrives on names the store. No bin is needed. | The reference dealership has one CDK-assigned NAT address to use for this. Can several CDK queues share one NAT address on different TCP ports, or does each queue need an address of its own? |
| The requesting branch or login printed on the label | The worker reads the store from the page itself. | Can a dealer, or CDK, add a field such as the branch code or the user to the standard parts and wholegoods label forms? |
| LPD in place of RAW | An LPD job comes with a control file that names the user and the host that sent it. | Does CDK's hosted writer offer LPD to a NAT printer? Would the control file carry the IntelliDealer login, or only a system name? |
| A read-only list of the queue's spooled files for one service login | Who printed each job and from which branch. The worker already accepts this as the optional `spool` evidence. | Is there an authorized way for one login to list every user's output on a queue? The reference dealership has not found one. |
| A small parts export of what changed today | A bin refresh that takes seconds and can run every few minutes. | Does your parts master carry a last-maintained date that a Data Miner query can filter on? |

## Tell us

If your dealership has one of these working, or CDK has told you it cannot be done, that saves the next dealer the same search. Open an issue on this repository, or send a pull request that changes this page.
