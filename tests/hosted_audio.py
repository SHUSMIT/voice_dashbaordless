"""Opt-in billable, synthetic browser calls against a hosted guest deployment."""
import asyncio
import base64
import json
import os
import time
import re
import unicodedata
import httpx
import websockets
import sarvam
from tests.language_matrix import digits

SAMPLES = {
    "en": ("I need someone to clean my kitchen in Mumbai on Monday at 9 AM for 900 rupees.",900,"Yes, confirm."),
    "hi": ("कल सुबह 10 बजे जयपुर में पंखा ठीक करवाना है। बजट 600 रुपये है।",600,"हाँ, पुष्टि करें।"),
    "bn": ("শুক্রবার সকাল 9 টায় কলকাতায় ঘর পরিষ্কার করতে হবে। বাজেট 800 টাকা।",800,"হ্যাঁ, নিশ্চিত করুন।"),
    "gu": ("કાલે સવારે 10 વાગ્યે અમદાવાદમાં દરવાજો ઠીક કરાવવો છે. બજેટ 700 રૂપિયા છે.",700,"હા, ખાતરી કરો."),
    "kn": ("ನಾಳೆ ಬೆಳಿಗ್ಗೆ 9 ಗಂಟೆಗೆ ಬೆಂಗಳೂರಿನಲ್ಲಿ ಮನೆ ಸ್ವಚ್ಛಗೊಳಿಸಬೇಕು. ಬಜೆಟ್ 800 ರೂಪಾಯಿ.",800,"ಹೌದು, ಖಚಿತಪಡಿಸಿ."),
    "ml": ("നാളെ രാവിലെ 10 മണിക്ക് കൊച്ചിയിൽ ഫാൻ നന്നാക്കണം. ബജറ്റ് 600 രൂപയാണ്.",600,"അതെ, സ്ഥിരീകരിക്കുക."),
    "mr": ("उद्या सकाळी 9 वाजता पुण्यात घर रंगवायचे आहे. बजेट 3000 रुपये आहे.",3000,"होय, पुष्टी करा."),
    "od": ("ଆସନ୍ତାକାଲି ସକାଳ 9 ଟାରେ ଭୁବନେଶ୍ୱରରେ ଘର ସଫା କରିବାକୁ ହେବ। ବଜେଟ୍ 800 ଟଙ୍କା।",800,"ହଁ, ନିଶ୍ଚିତ କରନ୍ତୁ।"),
    "pa": ("ਕੱਲ੍ਹ ਸਵੇਰੇ 10 ਵਜੇ ਅੰਮ੍ਰਿਤਸਰ ਵਿੱਚ ਪੱਖਾ ਠੀਕ ਕਰਵਾਉਣਾ ਹੈ। ਬਜਟ 600 ਰੁਪਏ ਹੈ।",600,"ਹਾਂ, ਪੁਸ਼ਟੀ ਕਰੋ।"),
    "ta": ("நாளை காலை 9 மணிக்கு சென்னையில் வீட்டை சுத்தம் செய்ய வேண்டும். பட்ஜெட் 900 ரூபாய்.",900,"ஆம், உறுதிப்படுத்துங்கள்."),
    "te": ("రేపు ఉదయం 10 గంటలకు హైదరాబాద్‌లో తలుపు బాగు చేయాలి. బడ్జెట్ 700 రూపాయలు.",700,"అవును, నిర్ధారించండి.")
}


CHECKS = {
    "en":("LATIN","mumbai","kitchen",9,"monday"),
    "hi":("DEVANAGARI","jaipur","fan",10,"tomorrow"),
    "bn":("BENGALI","kolkata|calcutta","house|home|room",9,"friday"),
    "gu":("GUJARATI","ahmedabad","door",10,"tomorrow"),
    "kn":("KANNADA","bengaluru|bangalore","house|home",9,"tomorrow"),
    "ml":("MALAYALAM","kochi|cochin","fan",10,"tomorrow"),
    "mr":("DEVANAGARI","pune","paint",9,"tomorrow"),
    "od":("ORIYA","bhubaneswar","house|home|room",9,"tomorrow"),
    "pa":("GURMUKHI","amritsar","fan",10,"tomorrow"),
    "ta":("TAMIL","chennai","house|home",9,"tomorrow"),
    "te":("TELUGU","hyderabad","door",10,"tomorrow")
}


def validate(result):
    script,city,task,hour,day=CHECKS[result["language"]]
    for field in ("greeting","readback","reply"):
        if not any(unicodedata.name(c,"").startswith(script) for c in result.get(field,"")):
            return field+" script"
    job=result["booking"]
    if not re.search(city,job["area"],re.I):
        return "city"
    if not re.search(task,job["title"],re.I):
        return "task"
    timing=job["scheduled"].lower().replace(".","")
    clock="nine" if hour==9 else "ten"
    if day not in timing or not re.search(rf"\b(0?{hour}|{clock})(?!\d)",timing) or "pm" in timing:
        return "schedule"


async def test(base,lang):
    text,pay,yes=SAMPLES[lang]
    result=dict(language=lang,scenario="hosted voice booking",input=text,passed=False)
    start=time.monotonic()
    async with httpx.AsyncClient(timeout=30) as client:
        try:
            login=(await client.post(base+"/api/demo/guest",json={"name":"meera"})).raise_for_status().json()
            token=login["token"]
            headers={"X-KaamCall-Session":token}
            clips=[await sarvam.synthesize(client,s,lang,False) for s in (text,yes)]
            async with websockets.connect(base.replace("https://","wss://")+"/browser-audio",origin=base,
                                          max_size=5000000,open_timeout=15) as ws:
                async def read():
                    return json.loads(await asyncio.wait_for(ws.recv(),45))
                await ws.send(json.dumps(dict(token=token,lang=lang)))
                assert (await read())["ready"]
                for i,field in enumerate(("greeting","readback","reply")):
                    msg=await read()
                    result[field]=msg["text"]
                    data=base64.b64decode(msg["audio"])
                    assert data[:4]==b"RIFF" and len(data)>2000
                    if i==1 and not re.search(rf"(?<!\d){pay}(?!\d)",digits(msg["text"]).replace(",","")):
                        break
                    if i==1 and lang=="pa" and not re.search("ਪੱਖ|ਫੈਨ|ਫ਼ੈਨ|fan",msg["text"],re.I):
                        result["error"]="fan missing in Punjabi readback"
                        break
                    if i==2 and lang=="pa" and not msg.get("done") and re.search(
                            r"(?<!\d)600(?!\d)",digits(msg["text"])) and re.search("ਪੱਖ|ਫੈਨ|ਫ਼ੈਨ|fan",msg["text"],re.I):
                        result["clarification"]=msg["text"]
                        retry=await sarvam.synthesize(client,"Yes, confirm.","en",False)
                        await ws.send(json.dumps(dict(mime="audio/wav",data=base64.b64encode(retry).decode())))
                        msg=await read()
                        result["reply"]=msg["text"]
                        assert base64.b64decode(msg["audio"])[:4]==b"RIFF"
                    if i<2:
                        await ws.send(json.dumps(dict(mime="audio/wav",data=base64.b64encode(clips[i]).decode())))
            jobs=(await client.get(base+"/api/demo",headers=headers)).raise_for_status().json()
            if jobs:
                result["booking"]={k:jobs[0][k] for k in ("pay","title","area","scheduled","status")}
            result["passed"]=bool(len(jobs)==1 and jobs[0]["pay"]==pay and jobs[0]["status"]=="Requested" and msg.get("done"))
            if result["passed"] and (issue:=validate(result)):
                result.update(passed=False,error=issue)
        except Exception as exc:
            result["error"]=type(exc).__name__+" "+str(getattr(getattr(exc,"response",None),"status_code",""))
        finally:
            if "headers" in locals():
                rows=await client.get(base+"/api/demo",headers=headers)
                for job in rows.raise_for_status().json():
                    (await client.post(base+"/api/demo/"+job["id"],headers=headers,json={"action":"cancel"})).raise_for_status()
                await client.post(base+"/api/demo/logout",headers=headers)
    result["seconds"]=round(time.monotonic()-start,2)
    print(json.dumps(result,ensure_ascii=False),flush=True)
    return result["passed"]


async def run():
    results=[]
    for lang in os.getenv("LANGS"," ".join(SAMPLES)).split():
        results.append(await test(os.environ["HOSTED_ORIGIN"].rstrip("/"),lang))
    return all(results)


if __name__=="__main__":
    raise SystemExit(not asyncio.run(run()))
