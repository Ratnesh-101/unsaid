import json
import os
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartParser

from app import assumptions, regex_reader, vision
from app.extract import extract, normalize_text
from app.precheck import build_report
from app.scenarios import evaluate

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"
SAMPLES = ROOT / "data" / "samples"
SAMPLE_IDS = ("in-nocost", "us-deferred", "disclosed-cheap")
MAX_FILE = 5 * 1024 * 1024
MAX_TEXT = 10_000
MAX_BODY = MAX_FILE + 64 * 1024
MAX_JSON = 64 * 1024
KEYLESS_NOTICE = "Read by a simple pattern reader because no model key is set. Check every value."
JSON_PATHS = ("/api/evaluate", "/api/precheck")
RATE_LIMIT = int(os.environ.get("UNSAID_RATE_LIMIT", "30"))  # requests a minute per address, reading routes only
RATE_WINDOW = 60
_hits = defaultdict(deque)

# Keeps uploads in memory: the default spools files over 1 MB to disk.
MultiPartParser.spool_max_size = MAX_BODY

app = FastAPI(title="Unsaid")
app.mount("/static", StaticFiles(directory=STATIC, check_dir=False), name="static")


class LimitJSONBody:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] not in JSON_PATHS:
            return await self.app(scope, receive, send)
        body, more = bytearray(), True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body += message.get("body", b"")
            more = message.get("more_body", False)
            if len(body) > MAX_JSON:
                response = JSONResponse({"detail": "request body is larger than 64 KB"}, 413)
                return await response(scope, receive, send)
        messages = [{"type": "http.request", "body": bytes(body), "more_body": False}]

        async def replay():
            return messages.pop() if messages else await receive()

        await self.app(scope, replay, send)


app.add_middleware(LimitJSONBody)


# The default handler echoes the input, which fails to serialise for NaN or Infinity.
@app.exception_handler(RequestValidationError)
def invalid_request(request, exc):
    return JSONResponse({"detail": "invalid input"}, 422)


def _page(name):
    path = STATIC / name
    if not path.is_file():
        raise HTTPException(404, "page not found")
    return FileResponse(path)


@app.get("/")
def index():
    return _page("index.html")


@app.get("/precheck")
def precheck_page():
    return _page("precheck.html")


def _sample(sample_id):
    if sample_id not in SAMPLE_IDS:
        raise HTTPException(404, "unknown sample")
    return json.loads((SAMPLES / f"{sample_id}.json").read_text(encoding="utf-8"))


@app.get("/api/samples")
def samples():
    return [{k: s[k] for k in ("id", "title", "market", "default")} for s in map(_sample, SAMPLE_IDS)]


@app.get("/api/samples/{sample_id}")
def sample(sample_id: str):
    data = _sample(sample_id)
    return {k: data[k] for k in ("id", "title", "market", "ad_text", "fields")}


def _image_type(data):
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def _limit(request):
    now = time.monotonic()
    if len(_hits) > 10_000:
        _hits.clear()
    seen = _hits[request.client.host if request.client else "unknown"]
    while seen and now - seen[0] > RATE_WINDOW:
        seen.popleft()
    if len(seen) >= RATE_LIMIT:
        wait = max(1, int(RATE_WINDOW - (now - seen[0])) + 1)
        raise HTTPException(429, f"too many requests, retry in {wait} s", headers={"Retry-After": str(wait)})
    seen.append(now)


def _fallback(text, why):
    notice = f"{why}, so this was read by a simple pattern reader. Check every value."
    return {**regex_reader.extract(text), "notice": notice}


def _run_extract(**kwargs):
    try:
        return extract(**kwargs)
    except vision.NoKey:
        if kwargs.get("text") is not None:
            return {**regex_reader.extract(kwargs["text"]), "notice": KEYLESS_NOTICE}
        raise HTTPException(503, "Reading your own offer needs a GEMINI_API_KEY. "
                                 "The sample offers work without one.") from None
    except vision.Busy as exc:
        if kwargs.get("text") is not None:
            return _fallback(kwargs["text"], "The model is busy")
        raise HTTPException(503, f"The reader is busy, retry in {exc.retry_after} s.",
                            headers={"Retry-After": str(exc.retry_after)}) from None
    except vision.ModelError:
        if kwargs.get("text") is not None:
            return _fallback(kwargs["text"], "The model could not be reached")
        raise HTTPException(503, "The offer could not be read just now. Try again, "
                                 "or use a sample offer.") from None


def _check_text(text):
    text = normalize_text(text)
    if not text.strip():
        raise HTTPException(400, "the text is empty")
    if len(text) > MAX_TEXT:
        raise HTTPException(413, f"text is longer than {MAX_TEXT} characters")
    return text


def _with_notice(result):
    if all(result["fields"][name]["status"] != "stated" for name in ("price", "months")):
        found = "No instalment offer found in this input."
        result["notice"] = f"{found} {result['notice']}" if "notice" in result else found
    return result


async def _read_form(request):
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BODY:
            raise HTTPException(413, "upload is larger than 5 MB")
    request._body = bytes(body)
    return await request.form()


@app.post("/api/extract")
async def api_extract(request: Request):
    _limit(request)
    form = await _read_form(request)
    text, upload = form.get("text"), form.get("file")
    has_text = isinstance(text, str) and text != ""
    has_file = isinstance(upload, UploadFile)
    if has_text == has_file:
        raise HTTPException(400, "send either text or one image file")
    if has_text:
        text = _check_text(text)
        result = await run_in_threadpool(_run_extract, text=text)
        return _with_notice({**result, "ad_text": text})
    data = await upload.read()
    if len(data) > MAX_FILE:
        raise HTTPException(413, "file is larger than 5 MB")
    mime = _image_type(data)
    if mime is None or upload.content_type not in (mime, "application/octet-stream"):
        raise HTTPException(415, "only PNG, JPEG or WebP images are accepted")
    result = await run_in_threadpool(_run_extract, image_bytes=data, mime=mime)
    return _with_notice({**result, "ad_text": None})


@app.get("/api/assumptions")
def api_assumptions():
    return assumptions.load()


class Evaluate(BaseModel):
    market: str
    price: float
    months: int
    terms: dict = {}
    known: dict = {}
    overrides: dict = {}
    cases: bool = False


@app.post("/api/evaluate")
def api_evaluate(body: Evaluate):
    offer = {"market": body.market, "price": body.price, "months": body.months, "terms": body.terms}
    if body.months > 120:
        raise HTTPException(422, "months must be 120 or fewer")
    try:
        return evaluate(offer, body.known, body.overrides, cases=body.cases)
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError, ZeroDivisionError) as exc:
        detail = str(exc).encode("ascii", "backslashreplace").decode("ascii")
        raise HTTPException(422, detail or "invalid input") from None


class Precheck(BaseModel):
    text: str | None = None
    sample_id: str | None = None


@app.post("/api/precheck")
def api_precheck(body: Precheck, request: Request):
    _limit(request)
    if (body.text is None) == (body.sample_id is None):
        raise HTTPException(400, "send either text or sample_id")
    if body.sample_id is not None:
        data = _sample(body.sample_id)
        return build_report({"market": data["market"], "fields": data["fields"]}, data["ad_text"])
    text = _check_text(body.text)
    result = _run_extract(text=text)
    report = build_report(result, text)
    result = _with_notice(result)
    return {**report, "notice": result["notice"]} if "notice" in result else report
