"""Browser-scoped public demos, separate from phone identities and from each other."""
import hashlib
import hmac
import secrets

from fastapi import HTTPException, Request, Response

from config import S
from local_accounts import roles

COOKIE = "__Host-kaam-demo"


def guest_page(page):
    return page.replace('<h2 id="loginHeading">', """
    <h2>Try a booking</h2>
    <p>Start as Meera. Open a second tab in this browser to reply as Arjun or Kavya.</p>
    <div class="demoChoices">
      <button type="button" data-guest="meera"><b>Meera</b><span>Customer →</span></button>
      <button type="button" data-guest="arjun"><b>Arjun</b><span>Provider →</span></button>
      <button type="button" data-guest="kavya"><b>Kavya</b><span>Provider →</span></button>
    </div>
    <small>Use sample details. Your demo stays in this browser. Voice, chat and job cards are processed by Sarvam.</small>
    <div class="divider">or</div>
    <h2 id="loginHeading">""").replace('</html>',"""<script>
    for(const button of document.querySelectorAll('[data-guest]')){
      button.onclick=async()=>{
        button.disabled=true
        try{loginAs(await api('/guest',{name:button.dataset.guest}))}
        catch(err){button.disabled=false;el('loginError').textContent=err.message}
      }
    }
    </script></html>""")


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
