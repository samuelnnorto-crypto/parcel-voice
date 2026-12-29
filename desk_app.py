"""Single-machine sample desk with a short-lived conversation per browser window."""

import argparse
import base64
import logging
import secrets
import threading
import time
import wave
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response

from engine import Desk, LocalChat, SampleCarrier
from speech import Speech

ROOT = Path(__file__).resolve().parent
MAX_AUDIO = 2_500_000
TTL = 900


def app_for(assets, port=18947, model_port=18746):
    speech = Speech(assets)
    model = LocalChat(model_port)
    target = f"127.0.0.1:{port}"
    origin = "http://" + target
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
    sessions = {}
    gate = threading.Lock()
    key = secrets.token_urlsafe(24)
    markup = (ROOT / "index.html").read_text(encoding="utf8").replace("__DESK_KEY__", key)
    headers = {
        "Cache-Control": "no-store",
        "Referrer-Policy": "no-referrer",
        "Content-Security-Policy": "default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; media-src 'self' data: blob:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
        "Permissions-Policy": "microphone=(self), camera=()",
        "X-Content-Type-Options": "nosniff",
    }

    @app.middleware("http")
    async def local(req, nxt):
        if req.headers.get("host") != target or req.headers.get("origin", origin) != origin:
            return JSONResponse({"detail": "Local requests only."}, status_code=403)
        if req.method == "POST":
            if not secrets.compare_digest(
                req.headers.get("x-desk-key", "").encode(), key.encode()
            ):
                return JSONResponse({"detail": "Reload this tab."}, status_code=403)
            try:
                length = int(req.headers.get("content-length", "-1"))
            except ValueError:
                length = -1
            if length < 0 or length > MAX_AUDIO:
                return JSONResponse({"detail": "Check clip length."}, status_code=413)
        res = await nxt(req)
        res.headers.update(headers)
        return res

    @app.get("/", response_class=HTMLResponse)
    def page():
        return markup

    @app.get("/samples/{i}")
    def sample(i: int):
        if i not in (1, 2, 3, 4):
            raise HTTPException(404)
        return Response((ROOT / "samples" / f"ask-{i}.wav").read_bytes(), media_type="audio/wav")

    @app.post("/reset")
    def reset(req: Request):
        with gate:
            now = time.monotonic()
            for sid in list(sessions):
                if now - sessions[sid][0] > TTL:
                    del sessions[sid]
            sessions.pop(req.headers.get("x-session", ""), None)
            while len(sessions) >= 12:
                del sessions[next(iter(sessions))]
            sid = secrets.token_hex(16)
            sessions[sid] = (now, Desk(model, SampleCarrier(fail_first=["7316"])))
            return {"session": sid}

    def process(sid, kind, raw):
        with gate:
            if sid not in sessions or time.monotonic() - sessions[sid][0] > TTL:
                sessions.pop(sid, None)
                raise HTTPException(409, "The session expired. Start a new conversation.")
            desk = sessions[sid][1]
            try:
                if kind == "text/plain":
                    if not 0 < len(raw) <= 800:
                        raise ValueError()
                    text = raw.decode("utf8")
                elif kind == "audio/wav":
                    text = speech.hear(raw)
                else:
                    raise HTTPException(415, "Send a mono WAV or plain text.")
            except (ValueError, EOFError, wave.Error):
                raise HTTPException(
                    400, "Use one short question or up to 20 seconds of mono PCM16 WAV."
                )
            turn = desk.run(text)
            sessions[sid] = (time.monotonic(), desk)
            try:
                sound = base64.b64encode(speech.speak(turn.reply, speed=1.01)).decode("ascii")
            except (RuntimeError, ValueError, OSError):
                sound = None
            return {"turn": turn.record(), "audio": sound}

    @app.post("/turn")
    async def turn(req: Request):
        from starlette.concurrency import run_in_threadpool

        buf = bytearray()
        async for piece in req.stream():
            if len(buf) + len(piece) > MAX_AUDIO:
                raise HTTPException(413, "Clip is too large.")
            buf.extend(piece)
        return await run_in_threadpool(
            process,
            req.headers.get("x-session", ""),
            req.headers.get("content-type", "").split(";")[0].lower(),
            bytes(buf),
        )

    return app


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--assets", type=Path, default=ROOT / "assets")
    ap.add_argument("--port", type=int, default=18947)
    ap.add_argument("--model-port", type=int, default=18746)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    app = app_for(args.assets, args.port, args.model_port)
    uvicorn.run(app, host="127.0.0.1", port=args.port, access_log=False, proxy_headers=False)
