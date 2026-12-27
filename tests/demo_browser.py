"""Exercise the dashboard with two independent sessions and no paid calls."""
import os, tempfile, subprocess, sys, time
from playwright.sync_api import sync_playwright
import httpx

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    env = dict(os.environ, MODE="sim",  SARVAM_API_KEY="", DISPATCH_PASSCODE="", DB_PATH=tmp+"/demo.db", VOICE_GATEWAY_URL="")
    base = "http://127.0.0.1:8319"
    proc = subprocess.Popen([sys.executable,"-m","uvicorn","main:app","--port","8319","--log-level","error"],env=env)
    try:
        browser = pw.chromium.launch()
        context = browser.new_context()
        for _ in range(40):
            if proc.poll() is not None:
                raise RuntimeError("test server stopped")
            try:
                httpx.get(base+"/health")
                break
            except httpx.ConnectError:
                time.sleep(.1)

        def click(name):
            page.get_by_role("button", name=name,exact=True).click()

        def login(username):
            page.set_default_timeout(7000)
            page.goto(base)
            page.locator("[name=username]").fill(username)
            click(username.title())
            click("Profile")
            click("Close profile")
        assert httpx.get(base+"/api/demo").status_code == 401
        page = customer = context.new_page()
        login("alex")
        page = provider = context.new_page()
        login("jordan")
        page = customer
        click("All services")
        page.locator("#choices button").first.click()
        for k,t in zip(["title","area","scheduled","pay"],["Fix sink","Austin","Tomorrow","120"]):
            page.locator("#bookForm [name="+k+"]").fill(t)
        click("Send request")
        page.get_by_text("Requested",exact=True).wait_for()
        page = provider
        page.reload()
        page.get_by_text("Requested",exact=True).wait_for()

        def headers(tab):
            return {"Authorization":"Bearer "+tab.evaluate("sessionStorage.sarvamDemoToken")}

        url = base+"/api/demo"
        job = httpx.get(url,headers=headers(customer)).json()[0]
        assert httpx.post(url,headers=headers(provider),json=job).status_code == 403
        assert httpx.post(url+"/"+job["id"],headers=headers(customer),json={"action":"accept"}).status_code == 403
        click("Accept ₹120")
        page.locator("article").get_by_text("Assigned",exact=True).wait_for()
        page = customer
        page.reload()
        click("Review")
        page.locator("article").get_by_text("Jordan",exact=True).wait_for()
        page = provider
        page.reload()
        click("Start work")
        click("Finish work")
        page.locator("article").get_by_text("Completed",exact=True).wait_for()
        assert "₹120" in page.locator("#monthly").inner_text()
        page = customer
        page.reload()
        click("5 ★")
        page.get_by_text("★ 5 / 5",exact=True).wait_for()
        assert not page.get_by_text("Not completed",exact=True).count()
        assert httpx.post(url+"/"+job["id"],headers=headers(customer),json={"action":"hold"}).status_code==409
        page.reload()
        page = provider
        page.reload()
        page.get_by_text("5.0",exact=True).wait_for()
        assert "₹120" in page.locator("#monthly").inner_text()
        click("History")
        page.locator("summary").click()
        assert "Fix sink" in page.locator("#records").inner_text()
        assert page.locator("#callTab").count()==0
        assert page.locator("#yearly").inner_text()=="₹120"
        page.keyboard.press("Escape")
        page.locator("#period").fill("2020-01")
        page.locator("#period").dispatch_event("change")
        assert page.locator("#yearly").inner_text()=="₹0"
        click("History")
        click("Close history")
        auth = headers(page)
        click("Sign out")
        page.locator("[name=username]").wait_for()
        assert httpx.get(url,headers=auth).status_code == 401
        print("PASS booking lifecycle, roles and history")
        browser.close()
    finally:
        proc.terminate()
        proc.wait()
