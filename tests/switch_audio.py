"""Real synthesized short replies after a different language. No phone traffic."""
import asyncio
import json
import httpx
import languages
import sarvam
from tests.language_matrix import CASES


async def run():
    failures=[]
    async with httpx.AsyncClient(timeout=30) as client:
        for i,(lang,phrases) in enumerate(CASES.items()):
            previous=list(CASES)[i-1]
            for n,expected in ((2,"yes"),(3,"cancel")):
                clip=await sarvam.synthesize(client,phrases[n],lang,False)
                text,detected=await sarvam.transcribe(client,clip,preferred=previous)
                first=text
                # An unrecognized short command needs clarification. A wrong command fails outright.
                if not languages.command(text):
                    retry={"ta":("ஆம், உறுதிப்படுத்துங்கள்.","ரத்து செய்யுங்கள்"),
                           "od":("ହଁ, ନିଶ୍ଚିତ କରନ୍ତୁ।","ବାତିଲ କରନ୍ତୁ।"),
                           "pa":("ਹਾਂ, ਪੁਸ਼ਟੀ ਕਰੋ।","ਰੱਦ ਕਰੋ।")}.get(lang,phrases[2:4])[n-2]
                    clip=await sarvam.synthesize(client,retry,lang,False)
                    text,detected=await sarvam.transcribe(client,clip,preferred=previous)
                ok=languages.command(text)==expected
                print(json.dumps(dict(previous=previous,language=lang,input=phrases[n],detected=detected,
                                      initial=first,transcript=text,expected=expected,passed=ok),ensure_ascii=False),flush=True)
                if not ok:
                    failures.append(lang)
    return bool(failures)


if __name__=="__main__":
    raise SystemExit(asyncio.run(run()))
