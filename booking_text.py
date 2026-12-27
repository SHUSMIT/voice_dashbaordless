"""Read a single unambiguous INR amount for editable booking drafts."""
import re
import unicodedata

UNITS = r"(?:rupees?|INR|rs\.?|रुपये|रुपए|रुपया|रुपयांचा|টাকায়|টাকায়|টাকা|টাকার|રૂપિયામાં|રૂપિયા|ರೂಪಾಯಿಗಳನ್ನು|ರೂಪಾಯಿಗೆ|ರೂಪಾಯಿ|രൂപയ്ക്ക്|രൂപ|ଟଙ୍କାରେ|ଟଙ୍କା|ਰੁਪਏ|ரூபாய்க்கு|ரூபாய்|రూపాయలకు|రూపాయలు)"
NUMBER = r"([0-9]{1,6}|[0-9]{1,2}(?:,[0-9]{2})?,[0-9]{3})"
MONEY = re.compile(
    rf"(?:₹|INR\b|Rs\.?)\s*{NUMBER}(?![0-9,]|\.\d)"
    rf"|(?<![0-9.,]){NUMBER}\s*{UNITS}(?!\w)", re.I)


def stated_price(text):
    normalized = "".join(str(unicodedata.decimal(ch)) if ch.isdecimal() else ch for ch in text)
    amounts = {int((a or b).replace(",","")) for a,b in MONEY.findall(normalized)}
    if len(amounts)==1 and 1<=next(iter(amounts))<=100000:
        return next(iter(amounts))
