"""streak.py — how many calendar months in a row the owner has kept the page up to date.

The panel's Done view says it after an import ("3 months in a row"), and says nothing when the
run is one month long. It rewards the doing, never the numbers: net worth falls in some months,
and those are the months a reward for a rise would stay away (2026-12-02, user 001).

The rule, in one line: counting back from the month of the newest import, every calendar month
with at least one import counts, and the first month without one ends the run. The day inside
the month does not matter — an import on the 2nd and one on the 30th keep the same month — so
nobody loses a run for being a few days late. Pure: dates in, a number out.
"""


def months(dates):
    """dates: ISO days ('2026-09-06'), any order, repeats allowed. The length of the run of
    consecutive calendar months that ends at the newest one; 0 when there is none."""
    seen = set()
    for d in dates or []:
        try:
            seen.add((int(str(d)[:4]), int(str(d)[5:7])))
        except ValueError:
            continue
    seen = {(y, m) for y, m in seen if 1 <= m <= 12}
    if not seen:
        return 0
    y, m = max(seen)
    n = 0
    while (y, m) in seen:
        n += 1
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return n
