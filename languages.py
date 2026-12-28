"""Short, unambiguous control phrases and localized draft status."""
import re
import unicodedata

# Longer or conditional replies still go through the full conversation logic.
YES = """
yes|yes confirm|yes please|confirm|yes please confirm|confirm it
हाँ|हां|जी हाँ|जी हां|हाँ पुष्टि करो|हाँ पुष्टि करें|हां पुष्टि करें|हाँ पक्का करो|हां पक्का करो|पुष्टि करें|हाँ कर दो
হ্যাঁ|হ্যাঁ নিশ্চিত করুন|নিশ্চিত করুন
હા|હા ખાતરી કરો|ખાતરી કરો
ಹೌದು ಖಚಿತಪಡಿಸಿಕೊಳ್ಳಿ|ಹೌದು|ಹೌದು ಖಚಿತಪಡಿಸಿ|ಖಚಿತಪಡಿಸಿ
അതെ|അതെ സ്ഥിരീകരിക്കുക|സ്ഥിരീകരിക്കുക
हो|होय|होय पुष्टी करा|पुष्टी करा
ହଁ|ହଁ ନିଶ୍ଚିତ କରନ୍ତୁ|ନିଶ୍ଚିତ କରନ୍ତୁ
ਹਾਂ ਖਾਤਰੀ ਕਰੋ|ਹਾਂ|ਹਾਂ ਪੁਸ਼ਟੀ ਕਰੋ|ਪੁਸ਼ਟੀ ਕਰੋ
ஆம்|ஆம் உறுதிப்படுத்துங்கள்|உறுதிப்படுத்துங்கள்
అవును|అవును నిర్ధారించండి|నిర్ధారించండి
"""
CANCEL = """
cancel|cancel it|no|रद्द करो|रद्द करें|नहीं|বাতিল করুন|না|રદ કરો|ના|ರದ್ದು ಮಾಡಿ|ಇಲ್ಲ
റദ്ദാക്കുക|ഇല്ല|रद्द करा|नाही|ବାତିଲ କରନ୍ତୁ|ନା|ਰੱਦ ਕਰੋ|ਨਹੀਂ|ரத்து செய்யுங்கள்|ரத்து செய்|இல்லை|రద్దు చేయండి|లేదు
"""


def normalized(text):
    return " ".join(re.sub("[,।.!]+"," ",unicodedata.normalize("NFC",text).casefold()).split())


COMMANDS = {normalized(phrase):intent for intent,words in (("yes",YES),("cancel",CANCEL))
            for phrase in words.strip().replace("\n","|").split("|") if phrase}


def command(text):
    if any(x in text for x in ("?","？")):
        return None
    return COMMANDS.get(normalized(text))


DRAFT = {
    "en":"Review the draft before sending. Nothing has been booked.",
    "hi":"भेजने से पहले विवरण जाँचें। अभी बुकिंग नहीं हुई है।",
    "bn":"পাঠানোর আগে তথ্য যাচাই করুন। এখনও বুকিং হয়নি।",
    "gu":"મોકલતાં પહેલાં વિગતો તપાસો. હજી બુકિંગ થયું નથી.",
    "kn":"ಕಳುಹಿಸುವ ಮೊದಲು ವಿವರಗಳನ್ನು ಪರಿಶೀಲಿಸಿ. ಇನ್ನೂ ಬುಕ್ ಆಗಿಲ್ಲ.",
    "ml":"അയയ്ക്കുന്നതിനുമുമ്പ് വിവരങ്ങൾ പരിശോധിക്കുക. ഇതുവരെ ബുക്ക് ചെയ്തിട്ടില്ല.",
    "mr":"पाठवण्यापूर्वी तपशील तपासा. अजून बुकिंग झालेले नाही.",
    "od":"ପଠାଇବା ପୂର୍ବରୁ ବିବରଣୀ ଯାଞ୍ଚ କରନ୍ତୁ। ଏଯାଏଁ ବୁକିଂ ହୋଇନାହିଁ।",
    "pa":"ਭੇਜਣ ਤੋਂ ਪਹਿਲਾਂ ਵੇਰਵੇ ਚੈੱਕ ਕਰੋ। ਅਜੇ ਬੁਕਿੰਗ ਨਹੀਂ ਹੋਈ।",
    "ta":"அனுப்பும் முன் விவரங்களைச் சரிபார்க்கவும். இன்னும் முன்பதிவு செய்யப்படவில்லை.",
    "te":"పంపే ముందు వివరాలు తనిఖీ చేయండి. ఇంకా బుక్ కాలేదు.",
}


def written_language(text):
    for name,code in (("BENGALI","bn"),("GUJARATI","gu"),("KANNADA","kn"),("MALAYALAM","ml"),
                      ("ORIYA","od"),("GURMUKHI","pa"),("TAMIL","ta"),("TELUGU","te"),("DEVANAGARI","hi")):
        if any(unicodedata.name(c,"").startswith(name) for c in text):
            if code=="hi" and re.search("होल्डवर|किती|उद्या|आहे|मला|पाहिजे|करायच|करा|माझ|वाजता|कृपया करून",text):
                return "mr"
            return code
    return "en"
