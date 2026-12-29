"""Fictional demo roles and loopback-only login."""
from fastapi import HTTPException, Request

providers={"arjun"}
roles={"meera":"customer","arjun":"provider"}


def register_login(app,session):
    @app.post("/api/demo/login")
    async def login(request: Request,body: dict):
        user=body.get("username")
        if request.client.host not in ("127.0.0.1","::1") or user not in roles:
            raise HTTPException(403)
        return session(user)


def login_page(page):
    return demo_page(page, hosted=False)


def demo_page(page, *, hosted):
    heading = '<h2 id="loginHeading">'
    phone = '<details><summary>Sign in by phone</summary>' if hosted else '<div hidden>'
    end = '</details>' if hosted else '</div>'
    choices = """
    <h2>Try the demo</h2>
    <p>No phone number or sign-in code needed.</p>
    <div class="demoChoices">
      <button type="button" data-guest="meera"><b>Meera</b><span>Customer →</span></button>
      <button type="button" data-guest="arjun"><b>Arjun</b><span>Service provider →</span></button>
    </div>
    <p>Post a job as Meera, then open Arjun in a second tab to negotiate the price.</p>
    <small>Use fictional details. Sarvam processes chat, audio and job cards.</small>
    """
    script = """
    <script>
    const demos = document.querySelectorAll('[data-guest]')
    async function enterDemo(name){
      demos.forEach(b=>b.disabled=true)
      try{
        loginAs(await api(DEMO_REQUEST))
      }catch(err){
        demos.forEach(b=>b.disabled=false)
        el('loginError').textContent=err.message
      }
    }
    for(const button of demos) button.onclick=()=>enterDemo(button.dataset.guest)
    const demoName = DEMO_NAME
    if(demoName){
      const other=demoName==='meera'?'arjun':'meera'
      const link=document.createElement('a')
      link.href='/?demo='+other
      link.target='_blank'
      link.rel='noopener'
      link.className='demoPartner'
      link.textContent=other==='arjun'?'Open Arjun (provider) ↗':'Open Meera (customer) ↗'
      el('dashboard').querySelector('.top').after(link)
    }else if(!username){
      const requested=new URLSearchParams(location.search).get('demo')
      if([...demos].some(b=>b.dataset.guest===requested)){
        history.replaceState(null,'','/')
        enterDemo(requested)
      }
    }
    </script>"""
    script = script.replace("DEMO_REQUEST", "'/guest',{name}" if hosted else "'/login',{username:name}")
    script = script.replace("DEMO_NAME", "username?.startsWith('guest_') && username.split('_').pop()"
                            if hosted else "username")
    return (page.replace(heading, choices + phone + heading, 1)
            .replace('<p id="loginError"', end + '<p id="loginError"', 1)
            .replace('</html>', script + '</html>'))
