"""Exercise the actual ASGI endpoints in a disposable database using live Sarvam translation."""
import json
import logging
import os
import re
import tempfile
from fastapi.testclient import TestClient
from tests.cross_language import QUERIES
from tests.language_matrix import digits


def run(tmp):
    os.environ.update(MODE="sim",DB_PATH=tmp+"/test.db",PHONE_CALLBACKS="false",
                      TWILIO_ACCOUNT_SID="",TWILIO_AUTH_TOKEN="",VOICE_GATEWAY_URL="",
                      TWILIO_VERIFY_SERVICE_SID="",KAAMCALL_TEST_FIXTURES="1",DISPATCH_PASSCODE="")
    logging.disable(logging.WARNING)
    import main as m
    m.queue_calls=lambda *_:None
    failures=[]
    with TestClient(m.app) as api:
        base="/api/demo"
        def login(user):
            return {"X-KaamCall-Session":api.post(base+"/login",json=dict(username=user)).json()["token"]}
        c,p,other=map(login,["alex","jordan","mia"])
        def post(url,user,**body):
            r=api.post(base+url,headers=user,json=body)
            assert r.status_code==200,r.status_code
            return r.json()
        def create(customer,amount):
            job=post("",customer,title="Repair tap",area="Delhi",scheduled="Tomorrow 4 PM",pay=amount)
            url="/"+job["id"]
            for action in ("accept","start","finish"):
                post(url,p,action=action,revision=0)
            return url
        post(create(c,375),c,action="rate",rating=4)
        post(create(c,625),c,action="rate",rating=5)
        post(create(other,815),other,action="hold")
        def snapshot():
            return [api.get(base,headers=h).json() for h in (p,c,other)]
        original=snapshot()
        for lang,phrases in QUERIES.items():
            for i,expected in enumerate([1000,2,1000,4.5,1000,815],1):
                r=api.post(base+"/assistant/ask",headers=c if i==5 else p,
                           json=dict(messages=[phrases[i]],month=m.now()[:7]))
                data=r.json()
                answer=data.get("answer","")
                ok=(r.status_code==200 and set(data)=={"answer"} and
                    str(expected) in re.findall(r"\d+(?:\.\d+)?",digits(answer).replace(",",""))
                    and snapshot()==original and (lang=="en" or not answer.isascii()))
                print(json.dumps(dict(language=lang,input=phrases[i],status=r.status_code,
                    expected=expected,answer=answer,passed=ok),ensure_ascii=False),flush=True)
                if not ok:
                    failures.append((lang,i))
            # Reset the in-process test client's request window between languages.
            m._rate.clear()
    return bool(failures)


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        raise SystemExit(run(tmp))
