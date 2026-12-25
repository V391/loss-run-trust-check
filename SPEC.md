# Spec: which loss run claims are safe to use

## The need

A broker gets loss runs from several carriers, each laid out differently. The numbers go into a renewal, so one wrong amount can mislead an underwriter or a client. Checking every number by hand removes the point of extracting them. The broker's real question is: **"Which of these can I use, and which do I need to look at?"**

This is my reading of the problem from public pages. I have not interviewed brokers for it.

## Requirements

| # | The broker needs to | So the product must |
|---|---|---|
| 1 | Trust what passed | Pass a claim only when something printed in the document confirms its amounts |
| 2 | Know why a claim was held | Give one plain reason with the two numbers that disagree |
| 3 | Check it quickly | Show the source row beside the values |
| 4 | Not mistake a calculated number for a printed one | Label a worked-out reserve and never count it as proof |
| 5 | Not lose data without knowing | Hold the document when a column is unknown, or when the claim count or a total does not match |
| 6 | Not recheck good claims | Hold only the bad row when that row explains the gap in the total |

## Workflow

1. Read the document into one format, with the source of each value.
2. Check each row, then the whole document.
3. Send each claim to one of three places: **Passed**, **Needs a person**, or **Nothing to check against**.
4. For each held claim, the person chooses to use it as read, correct it or ask the carrier.

## Not in this version

Scanned documents, writing corrections back, and rules for individual carriers. The review screen records a choice in the browser but does not change the data.

## What to build next, in order

1. **Find the row behind a wrong total.** In document E, two errors held all 9 claims because no single row could be blamed. Re-reading the amounts and testing which change closes the gap would cut that review work most.
2. **Learn columns from decisions.** When a person says "Expense Paid" is part of paid, save that for the carrier. It would have released all 6 claims in document G.
3. **Compare with the carrier's previous loss run.** Changed loss dates and descriptions are what these checks miss, and an earlier report is an independent source for them.

## How I would know it works

- **Wrong claims that passed**, from a regular hand check of a sample. This one matters most.
- **Share of claims a person has to open.** It should fall without the first number rising.
- **Time from upload to a usable set of claims.**
