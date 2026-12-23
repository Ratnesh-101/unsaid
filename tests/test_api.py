import pytest
from fastapi.testclient import TestClient

from app import main, vision

client = TestClient(main.app)
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32
AD = "Sofa $1,200.\r\nPay over 12 months."


@pytest.fixture
def model(monkeypatch):
    def complete_json(prompt, schema, image_bytes=None, mime=None):
        return {"market": "US", "fields": {
            "price": {"status": "stated", "value": 1200, "snippet": "$1,200"},
            "months": {"status": "stated", "value": 12, "snippet": "12 months"}}}

    monkeypatch.setattr(vision, "complete_json", complete_json)


@pytest.fixture
def no_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)


def test_samples_work_without_key(no_key):
    listing = client.get("/api/samples").json()
    assert [s["id"] for s in listing] == list(main.SAMPLE_IDS)
    assert [s["id"] for s in listing if s["default"]] == ["us-deferred"]
    for item in listing:
        sample = client.get(f"/api/samples/{item['id']}").json()
        assert set(sample) == {"id", "title", "market", "ad_text", "fields"}
        report = client.post("/api/precheck", json={"sample_id": item["id"]})
        assert report.status_code == 200
        assert report.json()["market"] == item["market"]
    assert client.get("/api/samples/nope").status_code == 404
    assert client.get("/api/assumptions").json()["version"] == "1"


@pytest.mark.parametrize("sample_id", main.SAMPLE_IDS)
def test_confirmed_sample_evaluates(sample_id):
    sample = client.get(f"/api/samples/{sample_id}").json()
    values = {k: v["value"] for k, v in sample["fields"].items()}
    payload = {"market": sample["market"], "price": values.pop("price"),
               "months": values.pop("months"), "terms": values}
    response = client.post("/api/evaluate", json=payload)
    assert response.status_code == 200, response.text
    verdict = response.json()["verdict"]
    if sample_id == "disclosed-cheap":
        assert verdict == "plan"


@pytest.mark.parametrize("payload", [
    {}, {"market": "US", "price": -1, "months": 12}, {"market": "US", "price": 100, "months": 0},
    {"market": "XX", "price": 100, "months": 6}, {"market": "US", "price": 100, "months": 100000},
    {"market": "IN", "price": 100, "months": 6, "terms": {"fee": "abc"}},
    {"market": "IN", "price": 100, "months": 6, "overrides": {"fee": {"low": 5, "high": 1}}},
])
def test_evaluate_rejects_invalid(payload):
    response = client.post("/api/evaluate", json=payload)
    assert response.status_code == 422
    assert "detail" in response.json()


def test_extract_text_and_image(model):
    body = client.post("/api/extract", files={"text": (None, AD)}).json()
    assert body["ad_text"] == AD.replace("\r\n", "\n")
    assert body["fields"]["price"]["status"] == "stated"
    body = client.post("/api/extract", files={"file": ("a.png", PNG, "image/png")}).json()
    assert body["ad_text"] is None
    assert client.post("/api/precheck", json={"text": AD}).status_code == 200


@pytest.mark.parametrize("files,status", [
    ({"file": ("a.gif", b"GIF89a0000", "image/gif")}, 415),
    ({"file": ("a.png", b"not an image", "image/png")}, 415),
    ({"file": ("a.jpg", PNG, "image/jpeg")}, 415),
    ({"file": ("a.png", PNG + b"0" * main.MAX_FILE, "image/png")}, 413),
    ({"file": ("a.png", b"0" * (main.MAX_BODY + 1), "image/png")}, 413),
    ({"text": (None, "x" * 10_001)}, 413),
    ({"text": (None, "  ")}, 400),
    ({"other": (None, "x")}, 400),
    ({"text": (None, "x"), "file": ("a.png", PNG, "image/png")}, 400),
])
def test_extract_limits(model, files, status):
    response = client.post("/api/extract", files=files)
    assert response.status_code == status
    assert "detail" in response.json()


def test_exact_text_limit_is_accepted(model):
    assert client.post("/api/extract", files={"text": (None, "x" * 10_000)}).status_code == 200


def test_no_key_is_503(no_key):
    # Keyless regex reader: pasted text extracts fine without an API key
    r = client.post("/api/extract", files={"text": (None, AD)})
    assert r.status_code == 200
    body = r.json()
    assert body["notice"] == main.KEYLESS_NOTICE
    assert body["fields"]["price"]["value"] == 1200
    assert body["fields"]["months"]["value"] == 12

    r = client.post("/api/precheck", json={"text": AD})
    assert r.status_code == 200
    body = r.json()
    assert body["notice"] == main.KEYLESS_NOTICE
    assert body["market"] == "US"

    # Image extraction still requires the API key
    r = client.post("/api/extract", files={"file": ("a.png", PNG, "image/png")})
    assert r.status_code == 503
    assert "GEMINI_API_KEY" in r.json()["detail"]


def _post_raw(path, content):
    return client.post(path, content=content, headers={"content-type": "application/json"})


@pytest.mark.parametrize("path,content", [
    ("/api/evaluate", '{"market": NaN, "price": 100, "months": 6}'),
    ("/api/evaluate", '{"market": "US", "price": 100, "months": Infinity}'),
    ("/api/precheck", '{"text": NaN}'),
    ("/api/precheck", '{"sample_id": -Infinity}'),
])
def test_non_finite_in_wrong_type_is_422(path, content):
    response = _post_raw(path, content)
    assert response.status_code == 422
    assert response.json() == {"detail": "invalid input"}


def test_surrogate_term_name_is_422():
    response = _post_raw("/api/evaluate",
                         '{"market": "US", "price": 100, "months": 6, "known": {"\\ud800": 1}}')
    assert response.status_code == 422
    assert "\\ud800" in response.json()["detail"]


@pytest.mark.parametrize("path", main.JSON_PATHS)
def test_json_body_limit(path):
    big = b" " * (64 * 1024 + 1)
    for content in (big, iter([big[:40_000], big[40_000:]])):
        response = _post_raw(path, content)
        assert response.status_code == 413
        assert "detail" in response.json()
    exact = b'{"sample_id": "us-deferred"}'.ljust(64 * 1024)
    assert _post_raw("/api/precheck", exact).status_code == 200


def test_json_body_limit_ignores_content_length():
    response = client.post("/api/precheck", content=b" " * (64 * 1024 + 1),
                           headers={"content-type": "application/json", "content-length": "2"})
    assert response.status_code == 413


def test_upload_above_json_limit_is_accepted(model):
    png = PNG + b"0" * (128 * 1024)
    response = client.post("/api/extract", files={"file": ("a.png", png, "image/png")})
    assert response.status_code == 200


def test_busy_image_is_503_with_delay(monkeypatch):
    def busy(*args, **kwargs):
        raise vision.Busy(59)

    monkeypatch.setattr(vision, "complete_json", busy)
    response = client.post("/api/extract", files={"file": ("a.png", PNG, "image/png")})
    assert response.status_code == 503
    assert response.json()["detail"] == "The reader is busy, retry in 59 s."
    assert response.headers["retry-after"] == "59"



@pytest.mark.parametrize("error,why", [(vision.Busy(59), "The model is busy"),
                                       (vision.ModelError("boom"), "The model could not be reached")])
def test_pasted_text_falls_back_to_the_pattern_reader(monkeypatch, error, why):
    def broken(*args, **kwargs):
        raise error

    monkeypatch.setattr(vision, "complete_json", broken)
    for response in (client.post("/api/extract", files={"text": (None, AD)}),
                     client.post("/api/precheck", json={"text": AD})):
        assert response.status_code == 200
        assert response.json()["notice"].startswith(why)


def test_reading_routes_are_rate_limited(monkeypatch):
    monkeypatch.setattr(main, "RATE_LIMIT", 3)
    codes = [client.post("/api/precheck", json={"sample_id": "us-deferred"}).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    refused = client.post("/api/extract", files={"text": (None, AD)})
    assert refused.status_code == 429 and int(refused.headers["retry-after"]) >= 1
    assert client.get("/api/samples").status_code == 200

def test_notice_when_there_is_no_offer(monkeypatch):
    monkeypatch.setattr(vision, "complete_json", lambda *a, **k: {"market": "US", "fields": {}})
    for files in ({"text": (None, "hello")}, {"file": ("a.png", PNG, "image/png")}):
        body = client.post("/api/extract", files=files).json()
        assert body["notice"] == "No instalment offer found in this input."
        assert body["fields"]["price"]["status"] == "missing"


def test_no_notice_for_an_offer(model):
    assert "notice" not in client.post("/api/extract", files={"text": (None, AD)}).json()


def test_evaluate_months_boundary():
    """`months` must be <= 120: 121 is rejected with 422, 120 succeeds."""
    over_limit = client.post(
        "/api/evaluate",
        json={"market": "US", "price": 100, "months": 121},
    )
    assert over_limit.status_code == 422

    at_limit = client.post(
        "/api/evaluate",
        json={"market": "US", "price": 100, "months": 120},
    )
    assert at_limit.status_code == 200


def test_extract_rejects_oversized_body():
    """Bodies larger than MAX_BODY are rejected with 413 before parsing."""
    response = client.post(
        "/api/extract",
        content=b"0" * (main.MAX_BODY + 1),
        headers={"Content-Type": "multipart/form-data; boundary=--unsaid"},
    )
    assert response.status_code == 413
    assert "upload is larger than 5 MB" in response.json()["detail"]


def test_extract_accepts_jpeg_and_webp(model):
    """Both JPEG and WebP headers pass _image_type and return 200."""
    jpeg = b"\xff\xd8\xff\xe0" + b"0" * 32
    webp = b"RIFF\x00\x00\x00\x00WEBP" + b"0" * 32

    jpeg_response = client.post(
        "/api/extract",
        files={"file": ("ad.jpg", jpeg, "image/jpeg")},
        data={"ad": AD},
    )
    assert jpeg_response.status_code == 200

    webp_response = client.post(
        "/api/extract",
        files={"file": ("ad.webp", webp, "image/webp")},
        data={"ad": AD},
    )
    assert webp_response.status_code == 200


def test_extract_large_upload_stays_in_memory(model, monkeypatch):
    """A >1 MB PNG must stay in the spooled buffer, never roll over to disk."""
    # Guard the parser config that keeps uploads (up to MAX_BODY) in memory.
    assert main.MultiPartParser.spool_max_size >= main.MAX_BODY
    # Any attempt to spill the buffer to disk fails the test immediately.
    monkeypatch.setattr(
        "tempfile.SpooledTemporaryFile.rollover",
        lambda *a, **k: pytest.fail("spooled to disk"),
    )

    big_png = PNG + b"0" * (2 * 1024 * 1024)
    response = client.post(
        "/api/extract",
        files={"file": ("ad.png", big_png, "image/png")},
        data={"ad": AD},
    )
    assert response.status_code == 200
