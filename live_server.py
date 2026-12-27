"""Serve local dashboards and isolated Twilio callbacks with a shared dispatch lock."""
import asyncio
import uvicorn
from config import number
from main import app
from voice_gateway import gateway

async def run(stop=None):
    servers=[uvicorn.Server(uvicorn.Config(service, host="127.0.0.1", port=port, log_level="warning"))
             for service, port in [(app,number("WEB_PORT",8017)),(gateway,number("VOICE_PORT",8377))]]
    async def shutdown():
        await stop.wait()
        for server in servers:
            server.should_exit=True
    watcher=asyncio.create_task(shutdown()) if stop else None
    try:
        await asyncio.gather(*(server.serve() for server in servers))
    finally:
        if watcher:
            watcher.cancel()

if __name__ == "__main__":
    asyncio.run(run())
