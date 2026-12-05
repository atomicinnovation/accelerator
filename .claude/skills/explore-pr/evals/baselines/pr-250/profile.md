# Review profile: PR 250 at 673863a

## Summary

| Measure | Value |
| --- | --- |
| Records | 263 |
| Sittings | 8 |
| Active time | 5 h 24 min |
| Lines first read | 10,073 |
| Read at a measurable pace | 1,216 |
| Confirmed in bulk | 8,827 |
| Read but untimed | 30 |
| Pace over every layer | 382 lines an hour |

## Sittings

A sitting ends where saves stop for more than 45 minutes. Its active time runs from its first save to its last, so reading done before the first save of a sitting is not counted.

| # | Start | End | Duration | Saves | Main kinds |
| --- | --- | --- | --- | --- | --- |
| 1 | 23 Nov 20:22 | 20:24 | 3 min | 3 | design 3 |
| 2 | 23 Nov 23:39 | 24 Nov 01:18 | 1 h 39 min | 19 | design 17, invariant 2 |
| 3 | 24 Nov 12:33 | 12:37 | 3 min | 7 | design 5, chapter 1, invariant 1 |
| 4 | 24 Nov 23:24 | 23:32 | 8 min | 5 | invariant 2, stop 2, design 1 |
| 5 | 25 Nov 20:22 | 20:38 | 16 min | 2 | design 1, invariant 1 |
| 6 | 26 Nov 00:23 | 01:38 | 1 h 15 min | 67 | finding 23, stop 20, file 11 |
| 7 | 26 Nov 10:39 | 11:10 | 31 min | 13 | stop 9, invariant 4 |
| 8 | 26 Nov 13:31 | 15:00 | 1 h 29 min | 147 | finding 47, lines 30, stop 30 |

## Pace by layer

Each changed line counts once, for the first verdict that claims it. A verdict's time runs from the previous verdict that read lines in the same sitting. A verdict is confirmed in bulk, and left out of the pace, when it was given together with others, when it is on a bulk passage, or when it read faster than 3,000 lines an hour. The first verdict of a sitting has no measurable time, so its lines are read but untimed. A layer has a pace once it has 100 paced lines over 10 minutes. The planning rate is the one the page uses for the layer's files until it has a pace.

| Layer | Lines read | Paced lines | Paced hours | Lines an hour | Confirmed | Untimed | Planning rate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Tests | 2,747 | 34 | 0.02 | not enough yet | 2,713 | 0 | 1,028 |
| Records and docs | 4,658 | 92 | 0.17 | not enough yet | 4,566 | 0 | 5,000 |
| Build system | 4 | 4 | 0.00 | not enough yet | 0 | 0 | 5,000 |
| Production code and prompts | 2,664 | 1,086 | 2.99 | 363 | 1,548 | 30 | 381 |
| **Every layer** | 10,073 | 1,216 | 3.18 | 382 | 8,827 | 30 | — |

## Bulk cutoff sensitivity

How the pace over every layer moves with the speed above which a verdict counts as confirmed in bulk. Verdicts given together, or on a bulk passage, are confirmed at every cutoff.

| Bulk cutoff | Paced lines | Paced hours | Lines an hour |
| --- | --- | --- | --- |
| 1,500 lines an hour | 943 | 3.04 | 310 |
| 3,000 lines an hour (in use) | 1,216 | 3.18 | 382 |
| 5,000 lines an hour | 1,407 | 3.23 | 435 |
| No cutoff | 5,479 | 3.36 | 1,633 |

## Confirmed gestures

Each confirmed gesture that saved more than one record at once, or first read more than 500 lines. Times are UTC.

| Saved | Records | Lines | Kinds |
| --- | --- | --- | --- |
| 26 Nov 00:43:05 | 9 | 4,440 | file 9 |
| 26 Nov 00:43:26 | 2 | 124 | file 2 |
| 26 Nov 14:56:31 | 1 | 523 | file 1 |
| 26 Nov 14:56:31 | 1 | 536 | file 1 |
| 26 Nov 14:59:58 | 1 | 736 | file 1 |
