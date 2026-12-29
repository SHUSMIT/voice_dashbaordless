"""Browser-scoped public demos, separate from phone identities and from each other."""
import hashlib
import hmac
import secrets

from fastapi import HTTPException, Request, Response

from config import S
from local_accounts import demo_page, roles

COOKIE = "__Host-kaam-demo"


def guest_page(page):
    return demo_page(page, hosted=True)


def register(app, main):
    @app.post("/api/demo/guest")
    async def guest(request: Request,response: Response,body: dict):
        main.check_rate(request,limit=24)
        name=body.get("name")
        if not isinstance(name,str) or name not in roles:
            raise HTTPException(400,"Choose a demo role.")
        browser=request.cookies.get(COOKIE) or secrets.token_urlsafe(32)
        group=hmac.new(S.app_secret.encode(),browser.encode(),hashlib.sha256).hexdigest()[:24]
        for alias,role in roles.items():
            uid="guest_"+group+"_"+alias
            main.ALIASES.add(uid)
            main.DEMO_ROLES[uid]=role
            if role=="provider":
                main.PROVIDERS.add(uid)
        response.set_cookie(COOKIE,browser,secure=True,httponly=True,samesite="strict",max_age=28800)
        return main.new_session("guest_"+group+"_"+name)
