"""Explicit time ranges and edge boundaries for provider availability."""
from schedule import overlaps

for left, right, expected in [
    ("Friday 10 AM", " friday 10 am ", True),
    ("Friday 10 AM to noon", "Friday 11 AM to 1 PM", True),
    ("Friday 10 AM to noon", "Friday noon to 1 PM", False),
    ("Friday 10 AM to noon", "Saturday 11 AM", False),
    ("Friday 10:15–11:30", "Friday 11:00", True),
    ("कल दोपहर", "कल दोपहर", True),
]:
    assert overlaps(left,right) == overlaps(right,left) == expected
print("PASS same-day schedules")

from booking_text import stated_price
assert stated_price("कल शाम 4 बजे। बजट 500 रुपए है।")==500
assert stated_price("₹१,५००")==1500
assert stated_price("বিকেল ৪টা ৫০০ টাকা")==500
assert stated_price("₹400 or ₹600") is None
assert stated_price("May 4 at 5 pm") is None
assert stated_price("₹100.50") is None
print("PASS explicit INR amounts")

from sarvam import spoken_money
assert spoken_money("900 ரூபாய்","ta")=="ஒன்பது நூறு ரூபாய்"
assert spoken_money("₹9000","ta")=="₹9000"
assert spoken_money("1,900 ரூபாய்","ta")=="1,900 ரூபாய்"
assert spoken_money("900 rupees","en")=="900 rupees"
