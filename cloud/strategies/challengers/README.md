# Challengers

A challenger is a new idea that runs as its own paper book next to the champion, from the
day it is registered. Register it BEFORE it has any forward days, and never edit it after.

One file per challenger, `strategies/challengers/<name>.json`:

```json
{
 "name": "max_breakout_10d",
 "registered": "2026-12-20",
 "start": "2026-12-20",
 "challenges": "max_breakout",
 "family": "max_breakout",
 "settings": {"lookback": 10, "variant": "max"},
 "target_vol": 0.10,
 "start_cash": 1000,
 "hypothesis": "one sentence: what should be better and why, written before any result"
}
```

`family` must be a name in `doom/engine.py` FAMILIES (add the function there first, with a
self-test). `start` must be the registration day or later, never earlier: days before it
were not forward days.

Promotion (done by hand in a session, never inside a daily run): see `weekly_review.py`.
A challenger replaces the champion book it challenges only when the review says PROMOTE.
To retire a challenger without promoting it, add `"retired": "<date>"` and move the file to
`archive/`.
