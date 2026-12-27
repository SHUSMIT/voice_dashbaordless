"""Compare explicit same-day intervals without guessing dates from free text."""
import re

CLOCK = r"(?:noon|midnight|(?:[01]?\d|2[0-3])(?::[0-5]\d)?\s*(?:[ap]\.?m\.?)?)"
SLOT = re.compile(rf"(.+?)\s+(?:at |from )?({CLOCK})(?:\s*(?:to|[-–—])\s*({CLOCK}))?")


def minutes(clock):
    if clock in ("noon","midnight"):
        return 720 if clock == "noon" else 0
    clock = clock.replace(" ","").replace(".","")
    period = clock[-2:] if clock.endswith("m") else ""
    hour, _, minute = clock.removesuffix(period).partition(":")
    h = int(hour)
    if period:
        h = h % 12 + (12 if period == "pm" else 0)
    return h*60 + int(minute or 0)


def overlaps(left, right):
    a,b = (" ".join(s.casefold().split()) for s in (left,right))
    if a==b:
        return True
    x,y = SLOT.fullmatch(a), SLOT.fullmatch(b)
    if not x or not y or x[1]!=y[1]:
        return False
    start, other = minutes(x[2]), minutes(y[2])
    end = minutes(x[3]) if x[3] else start+1
    until = minutes(y[3]) if y[3] else other+1
    return start < until and other < end
