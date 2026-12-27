"""Fictional accounts for the loopback demo only."""
from fastapi import HTTPException, Request

providers={"arjun","kavya"}
roles={"meera":"customer","arjun":"provider","kavya":"provider"}


def register_login(app,session):
    @app.post("/api/demo/login")
    async def login(request: Request,body: dict):
        user=body.get("username")
        if request.client.host not in ("127.0.0.1","::1") or user not in roles:
            raise HTTPException(403)
        return session(user)


def login_page(page):
    choices = "".join(
        f'<button type="button" data-demo="{name}"><b>{name.title()}</b><span>{role.title()} →</span></button>'
        for name,role in roles.items())
    return page.replace('<h2 id="loginHeading">', f"""
    <h2>Try KaamCall</h2>
    <p>Book a job as Meera. Open another tab as Arjun or Kavya to reply to her offer.</p>
    <div class="demoChoices">{choices}</div>
    <small>Local demo · Sarvam AI · 10 Indian languages and English</small>
    <div hidden><h2 id="loginHeading">""").replace('</form></div>','</div></form></div>',1).replace(
        '</html>', """<script>
        for(const b of document.querySelectorAll('[data-demo]')){
          b.onclick=async()=>{
            try{loginAs(await api('/login',{username:b.dataset.demo}))}
            catch(err){b.textContent=err.message}
          }
        }
        </script></html>""")
