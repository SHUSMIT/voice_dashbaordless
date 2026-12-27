"""Fictional accounts for isolated test runs only."""
from fastapi import HTTPException
from store import new_id, now

providers={"jordan","sam"}
roles={**dict.fromkeys(("alex","mia","chris"),"customer"),**dict.fromkeys(providers,"provider")}

def register_login(app,session):
    @app.post("/api/demo/login")
    async def login(body: dict):
        user=body.get("username","").lower()
        if user not in roles:
            raise HTTPException(401,"Unknown fixture")
        return session(user)

def login_page(page):
    js="""<script>
    for(const user of ['alex','mia','chris','jordan','sam']){
      const b=document.createElement('button')
      b.type='button';b.textContent=user[0].toUpperCase()+user.slice(1)
      b.onclick=()=>{loginForm.elements.username.value=user;loginForm.requestSubmit()}
      loginForm.prepend(b)
    }
    loginForm.addEventListener('submit',async e=>{
      const username=loginForm.elements.username.value
      if(!/^[a-z]+$/i.test(username))return
      e.preventDefault();e.stopImmediatePropagation()
      loginAs(await api('/login',{username}))
    },true)
    </script>"""
    return page.replace('</html>',js+'</html>')

# Demo roster. The 555-01xx numbers are reserved for fiction, so they can never reach a real phone.
DEMO_WORKERS = [
    ("Ramesh", "+15550100101", "plumber", "hi", "Indiranagar"),
    ("Suresh", "+15550100102", "plumber", "hi", "Koramangala"),
    ("Imran", "+15550100103", "electrician", "hi", "Indiranagar"),
    ("Lakshmi", "+15550100104", "cleaner", "en", "HSR Layout"),
    ("Anil", "+15550100105", "loader", "hi", "Whitefield"),
    ("Karthik", "+15550100106", "plumber", "en", "HSR Layout"),
]


async def seed(store) -> None:
    if await store.select("workers", limit=1):
        return
    for name, phone, trade, lang, area in DEMO_WORKERS:
        await store.insert("workers", {
            "id": new_id(), "name": name, "phone": phone, "trade": trade,
            "lang": lang, "area": area, "active": 1, "created_at": now(),
        })
