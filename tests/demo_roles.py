"""Exercise both demo entry points without credentials or external calls."""
import os
import subprocess
import sys
import tempfile
import time

import httpx
from playwright.sync_api import sync_playwright


def check(browser, hosted, tmp):
    env = dict(os.environ, MODE="sim", KAAMCALL_TEST_FIXTURES="0",
               KAAMCALL_LOCAL=str(int(not hosted)), HOSTED_GUESTS=str(int(hosted)),
               DB_PATH=f"{tmp}/{hosted}.db", PHONE_CALLBACKS="false",
               SARVAM_API_KEY="", TWILIO_ACCOUNT_SID="", TWILIO_AUTH_TOKEN="",
               TWILIO_VERIFY_SERVICE_SID="", DISPATCH_PASSCODE="", VOICE_GATEWAY_URL="")
    base = "http://127.0.0.1:8373"
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--port",
                               "8373", "--log-level", "error"], env=env)
    context = browser.new_context(viewport={"width": 390, "height": 844})
    context.set_default_timeout(10000)
    try:
        with httpx.Client() as client:
            for _ in range(150):
                assert server.poll() is None
                try:
                    if client.get(base + "/health").is_success:
                        break
                except httpx.ConnectError:
                    time.sleep(.1)
        customer = context.new_page()
        customer.goto(base)
        assert customer.locator("[data-guest]").count() == 2
        assert not customer.locator("input[type=tel]").is_visible()
        if hosted:
            customer.locator("#login summary").click()
            assert customer.locator("input[type=tel]").is_visible()
        customer.click("[data-guest=meera]")
        with context.expect_page() as opened:
            customer.click(".demoPartner")
        provider = opened.value
        provider.wait_for_selector(".demoPartner")
        assert customer.evaluate("role") == "customer"
        assert provider.evaluate("role") == "provider"
        for tab in (customer, provider):
            assert tab.evaluate("document.body.scrollWidth <= innerWidth")
        job = customer.evaluate("api('',{title:'Fix tap',area:'Delhi',scheduled:'Tomorrow 4 PM',pay:500})")
        assert provider.evaluate("api('')")[0]["id"] == job["id"]
        if hosted:
            other = browser.new_page()
            other.goto(base + "/?demo=arjun")
            other.wait_for_selector(".demoPartner")
            assert other.evaluate("api('')") == []
            other.close()
        print("PASS", "hosted" if hosted else "local", flush=True)
    finally:
        context.close()
        server.terminate()
        server.wait()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        browser = pw.chromium.launch()
        for hosted in (True, False):
            check(browser, hosted, tmp)
        browser.close()
