"""Website API tests (AI calls stubbed)."""
import io
import time
from pathlib import Path

import pytest

from fundo import llm, plans, store, study
from web import jobs
from web.app import create_app


@pytest.fixture(scope="module")
def client():
    import os
    os.environ["ADMIN_PASSWORD"] = "adminpw"
    os.environ["WEB_THROTTLE"] = "0"
    return create_app().test_client()


def hdr(tok):
    return {"Authorization": f"Bearer {tok}"}


def signup(c, phone, **kw):
    r = c.post("/api/auth/signup", json={"phone": phone, "name": "Tendai M", "password": "secret1", "level_type": "olevel", "grade": "Form 3", **kw})
    return r


def test_signup_login_profile(client):
    r = signup(client, "263789990001")
    assert r.status_code == 200, r.json
    tok = r.json["token"]
    assert r.json["user"]["plan"] == "FREE" and r.json["user"]["usage"]["chat"]["left"] == 25
    assert signup(client, "263789990001").status_code == 409
    assert client.post("/api/auth/login", json={"phone": "263789990001", "password": "bad"}).status_code == 401
    ok = client.post("/api/auth/login", json={"phone": "+263 78 999 0001", "password": "secret1"})
    assert ok.status_code == 200
    assert client.get("/api/me").status_code == 401
    me = client.get("/api/me", headers=hdr(tok)).json["user"]
    assert me["referral_code"] and me["grade"] == "Form 3"
    assert client.put("/api/me", headers=hdr(tok), json={"school": "ABC High", "grade": "Form 4"}).json["user"]["grade"] == "Form 4"


def test_validation(client):
    assert signup(client, "12").status_code == 400
    assert client.post("/api/auth/signup", json={"phone": "263789990002", "name": "A", "password": "x"}).status_code == 400


def test_whatsapp_account_needs_code(client):
    store.update("263789990003", name="WA student", welcomed=1)
    r = signup(client, "263789990003")
    assert r.status_code == 403 and r.json["need_code"]
    store.set_flag("webcode:263789990003", {"code": "123456", "exp": time.time() + 600})
    assert signup(client, "263789990003", code="000000").status_code == 403
    assert signup(client, "263789990003", code="123456").status_code == 200
    # reset password with a new code
    store.set_flag("webcode:263789990003", {"code": "654321", "exp": time.time() + 600})
    assert client.post("/api/auth/reset", json={"phone": "263789990003", "code": "654321", "password": "newpass1"}).status_code == 200
    assert client.post("/api/auth/login", json={"phone": "263789990003", "password": "newpass1"}).status_code == 200


def test_referral(client):
    a = signup(client, "263789990004").json
    code = a["user"]["referral_code"]
    b = signup(client, "263789990005", referral=code)
    assert b.status_code == 200, b.json
    assert b.json["referred"] is True
    assert client.get("/api/me", headers=hdr(a["token"])).json["user"]["bonus"]["chats"] == 5


def test_chat_limits_and_error_not_counted(client, monkeypatch):
    tok = signup(client, "263789990006").json["token"]
    monkeypatch.setattr(llm, "complete", lambda *a, **k: "The answer is $x=2$.")
    r = client.post("/api/chat", headers=hdr(tok), json={"messages": [{"role": "user", "content": "hi"}]})
    assert r.status_code == 200 and "x=2" in r.json["reply"]
    assert client.get("/api/me", headers=hdr(tok)).json["user"]["usage"]["chat"]["left"] == 24

    def boom(*a, **k):
        raise RuntimeError("busy")
    monkeypatch.setattr(llm, "complete", boom)
    assert client.post("/api/chat", headers=hdr(tok), json={"messages": [{"role": "user", "content": "hi"}]}).status_code == 503
    assert client.get("/api/me", headers=hdr(tok)).json["user"]["usage"]["chat"]["left"] == 24
    monkeypatch.setattr(llm, "complete", lambda *a, **k: "ok")
    for _ in range(24):
        assert client.post("/api/chat", headers=hdr(tok), json={"messages": [{"role": "user", "content": "x"}]}).status_code == 200
    r = client.post("/api/chat", headers=hdr(tok), json={"messages": [{"role": "user", "content": "x"}]})
    assert r.status_code == 429 and r.json["limit"]


def wait(client, tok, jid):
    for _ in range(100):
        j = client.get(f"/api/jobs/{jid}", headers=hdr(tok)).json
        if j["status"] != "running":
            return j
        time.sleep(0.05)
    raise AssertionError("job stuck")


def test_project_job_charges_only_on_success(client, monkeypatch, tmp_path):
    tok = signup(client, "263789990007").json["token"]
    pdf = tmp_path / "p.pdf"
    pdf.write_bytes(b"%PDF-1.4 test")
    monkeypatch.setattr(study, "project_pdf", lambda *a, **k: pdf)
    j = wait(client, tok, client.post("/api/project", headers=hdr(tok), json={"subject": "Geography", "topic": "Soil"}).json["job"])
    assert j["status"] == "done" and j["files"][0]["kind"] == "pdf"
    f = client.get(f"/api/jobs/{j['id']}/file/0", headers=hdr(tok))
    assert f.status_code == 200 and f.data.startswith(b"%PDF")
    assert client.get(f"/api/jobs/{j['id']}/file/0", headers=hdr(signup(client, "263789990008").json["token"])).status_code == 404   # not someone else's job
    # free plan = 1 pdf/day, now used
    assert client.post("/api/project", headers=hdr(tok), json={"subject": "Maths"}).status_code == 429

    tok2 = signup(client, "263789990009").json["token"]

    def fail(*a, **k):
        raise RuntimeError("AI busy")
    monkeypatch.setattr(study, "project_pdf", fail)
    j = wait(client, tok2, client.post("/api/project", headers=hdr(tok2), json={"subject": "Maths"}).json["job"])
    assert j["status"] == "error" and "AI busy" in j["error"]
    assert client.get("/api/me", headers=hdr(tok2)).json["user"]["usage"]["pdf"]["left"] == 1


def test_mock_and_quiz(client, monkeypatch, tmp_path):
    tok = signup(client, "263789990010").json["token"]
    a, b = tmp_path / "a.pdf", tmp_path / "b.pdf"
    a.write_bytes(b"%PDF a"), b.write_bytes(b"%PDF b")
    monkeypatch.setattr(study, "mock_exam_pdf", lambda *a_, **k: (a, b, {"from_bank": 5, "generated": 2, "total": 60, "n": 7}))
    subj = study.exam_subjects("ZIMSEC", "O-Level")[0]
    j = wait(client, tok, client.post("/api/mock", headers=hdr(tok), json={"board": "ZIMSEC", "level": "O-Level", "subject": subj}).json["job"])
    assert j["status"] == "done" and len(j["files"]) == 2 and "5 real past-paper" in j["text"]
    assert client.post("/api/mock", headers=hdr(tok), json={"board": "ZIMSEC", "level": "O-Level", "subject": "Nope"}).status_code == 400
    monkeypatch.setattr(study, "quiz_questions", lambda *a, **k: [{"question": "q", "options": ["a", "b", "c", "d"], "answer": 1, "explanation": "e"}])
    assert client.post("/api/quiz", headers=hdr(tok), json={"subject": "Bio"}).json["questions"][0]["answer"] == 1


def test_library_flow(client, tmp_path):
    tok = signup(client, "263789990011").json["token"]
    f = tmp_path / "paper.pdf"
    f.write_bytes(b"%PDF-1.4 paper")
    mid = store.add_material(category="paper", level="olevel", subject="WebTestMaths", year="2022", title="November 2022 P1", file="", url="", status="approved", sha256="x1")
    from fundo import library
    library.DIR.mkdir(parents=True, exist_ok=True)
    (library.DIR / "w.pdf").write_bytes(b"%PDF-1.4 hello")
    store.add_material(category="paper", level="olevel", subject="WebTestMaths", year="2021", title="June 2021 P2", file="w.pdf", sha256="x2", status="approved")
    subs = client.get("/api/library/subjects?category=paper&level=olevel").json["subjects"]
    assert any(s["name"] == "WebTestMaths" and s["has"] for s in subs) and any(not s["has"] for s in subs)
    items = client.get("/api/library/list?category=paper&level=olevel&subject=WebTestMaths").json["items"]
    assert [i["year"] for i in items] == ["2022", "2021"]                      # newest first
    assert client.get(f"/api/library/download/{items[1]['id']}").status_code == 401
    d = client.get(f"/api/library/download/{items[1]['id']}", headers=hdr(tok))
    assert d.status_code == 200 and d.data.startswith(b"%PDF")
    up = client.post("/api/library/upload", headers=hdr(tok), data={"file": (io.BytesIO(b"%PDF-1.4 new upload"), "Nov 2023 maths p1.pdf"), "category": "paper", "subject": "Mathematics", "level": "olevel"},
                     content_type="multipart/form-data")
    assert up.status_code == 200 and up.json["approved"] is False
    assert client.post("/api/library/request", headers=hdr(tok), json={"text": "ZIMSEC Physics textbook"}).status_code == 200


def test_payment_proof_and_admin(client):
    tok = signup(client, "263789990012").json["token"]
    shot = io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"0" * 50)
    r = client.post("/api/pay/proof", headers=hdr(tok), data={"plan": "BASIC", "file": (shot, "s.png")}, content_type="multipart/form-data")
    assert r.status_code == 200
    assert client.post("/api/pay/proof", headers=hdr(tok), data={"plan": "BASIC", "file": (io.BytesIO(b"junk"), "s.png")}, content_type="multipart/form-data").status_code == 400
    assert client.get("/api/admin/stats").status_code == 401
    assert client.get("/api/admin/stats", headers=hdr(tok)).status_code == 401                # student token is not an admin token
    assert client.post("/api/admin/login", json={"username": "admin", "password": "wrong"}).status_code == 401
    at = client.post("/api/admin/login", json={"username": "admin", "password": "adminpw"}).json["token"]
    pays = client.get("/api/admin/payments", headers=hdr(at)).json["payments"]
    p = next(x for x in pays if x["phone"] == "263789990012")
    assert p["status"] == "proof"
    assert client.get(p["proof_url"], headers=hdr(at)).status_code == 200
    assert client.post(f"/api/admin/payments/{p['id']}", headers=hdr(at), json={"action": "approve"}).status_code == 200
    u = client.get("/api/me", headers=hdr(tok)).json["user"]
    assert u["plan"] == "BASIC" and u["credits"] == plans.PLAN_CREDITS["BASIC"]
    assert client.post(f"/api/admin/payments/{p['id']}", headers=hdr(at), json={"action": "approve"}).status_code == 400      # no double activation


def test_admin_uploads_gifts_and_notices(client):
    tok = signup(client, "263789990013").json["token"]
    at = client.post("/api/admin/login", json={"username": "admin", "password": "adminpw"}).json["token"]
    mid = store.add_material(category="textbook", level="olevel", subject="Physics", title="Physics Book", file="", url="https://example.com/a.pdf", sha256="x3", uploader="263789990013", status="pending")
    assert client.post(f"/api/admin/materials/{mid}", headers=hdr(at), json={"action": "approve"}).status_code == 200
    assert store.material(mid)["status"] == "approved"
    code = client.post("/api/admin/gift", headers=hdr(at), json={"plan": "PRO"}).json["code"]
    r = client.post("/api/redeem", headers=hdr(tok), json={"code": code})
    assert r.status_code == 200 and r.json["user"]["plan"] == "PRO"
    assert client.post("/api/redeem", headers=hdr(tok), json={"code": code}).status_code == 400
    client.post("/api/admin/announce", headers=hdr(at), json={"text": "Exams next week!"})
    assert client.get("/api/me", headers=hdr(tok)).json["notices"][-1]["text"] == "Exams next week!"
    assert client.post("/api/admin/users/263789990013", headers=hdr(at), json={"action": "block"}).status_code == 200
    assert client.get("/api/me", headers=hdr(tok)).status_code == 403


def test_schools_config_and_static(client):
    assert client.get("/api/schools?q=ard").json["schools"]
    assert len(client.get("/api/config").json["plans"]) == 5
    assert b"Fundo AI" in client.get("/").data and client.get("/some/route").status_code == 404 and client.get("/app/chat").status_code == 200
    assert client.get("/api/nope").status_code == 404
    assert client.get("/dist/app.js").status_code == 200 and client.get("/img/mascot.png").status_code == 200


def test_no_leaked_secrets():
    root = Path(__file__).resolve().parents[1] / "web"
    blob = "".join(p.read_text(errors="ignore") for p in root.rglob("*") if p.is_file() and p.suffix in (".py", ".js", ".html", ".css"))
    for bad in ("darex@123", "darexmucheri", "cluster0.uwf6z", "nvapi-", "cMd7EoTw", "subzero", "gleeze"):
        assert bad not in blob


def test_mounts_on_the_whatsapp_webhook_app():
    from flask import Flask
    from web.app import mount
    import wa_webhook
    app = wa_webhook.create_app(lambda *a, **k: None, verify_token="v", app_secret="s", phone_number_id="1", health_root=False)
    mount(app)
    c = app.test_client()
    assert b"Fundo AI" in c.get("/").data and c.get("/api/config").status_code == 200
    assert c.get("/webhook?hub.mode=subscribe&hub.verify_token=v&hub.challenge=42").data == b"42"


def test_client_build_is_committed():
    root = Path(__file__).resolve().parents[1] / "web"
    assert (root / "static/dist/app.js").stat().st_size > 100_000 and (root / "static/dist/app.css").is_file()
    assert (root / "client/src/main.tsx").is_file() and (root / "client/package.json").is_file()
    assert not (root / "client/node_modules").exists() or (root / "client/node_modules").is_symlink() is False


def test_seo_pages_and_robots(client):
    t = client.get("/plans").get_data(as_text=True)
    assert "<title>Plans" in t and 'rel="canonical" href="https://fundoai.cv/plans"' in t and "og:image" in t
    assert "noindex" in client.get("/app").get_data(as_text=True)
    assert "Sitemap: https://fundoai.cv/sitemap.xml" in client.get("/robots.txt").get_data(as_text=True)
    sm = client.get("/sitemap.xml").get_data(as_text=True)
    assert "https://fundoai.cv/features" in sm and "/admin" not in sm
    assert "ZIMSEC &amp; Cambridge" in client.get("/").get_data(as_text=True)


# ---------------------------------------------------------------- v5: Caimex media, chat attachments, suggestions, notifications
def _wait(c, tok, jid, tries=60):
    for _ in range(tries):
        j = c.get(f"/api/jobs/{jid}", headers=hdr(tok)).json
        if j["status"] in ("done", "error"):
            return j
        time.sleep(0.1)
    raise AssertionError("job did not finish")


def test_caimex_models_images_audio(client, monkeypatch):
    from fundo import caimex
    monkeypatch.setenv("CAIMEX_API_KEY", "test-key")
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 40
    monkeypatch.setattr(caimex, "models", lambda kind: [{"id": f"{kind}-1", "name": f"{kind} one"}])
    monkeypatch.setattr(caimex, "voices", lambda model: [{"id": "alloy", "name": "Alloy", "language": "en"}])
    monkeypatch.setattr(caimex, "image_generate", lambda prompt, model, size="", quality="", n=1: [(png, "png")] * n)
    monkeypatch.setattr(caimex, "image_edit", lambda *a, **k: [(png, "png")])
    monkeypatch.setattr(caimex, "speech", lambda *a, **k: (b"ID3audio", "audio/mpeg"))
    monkeypatch.setattr(caimex, "transcribe", lambda *a, **k: {"text": "hello class", "model": "stt-1"})
    monkeypatch.setattr(caimex, "music", lambda *a, **k: [{"bytes": b"ID3m", "format": "mp3", "content_type": "audio/mpeg", "lyrics": "la la"}])
    monkeypatch.setattr(caimex, "dub", lambda *a, **k: (b"RIFFdub", "audio/wav", "Mhoro"))
    monkeypatch.setattr(caimex, "call_analysis", lambda *a, **k: {"summary": "ok", "qa_overall": 80})
    tok = signup(client, "263789990051").json["token"]
    assert client.get("/api/ai/models?kind=image").status_code == 401
    assert client.get("/api/ai/models?kind=tts", headers=hdr(tok)).json["models"][0]["id"] == "tts-1"
    assert client.get("/api/ai/voices?model=tts-1", headers=hdr(tok)).json["voices"][0]["id"] == "alloy"
    # validation
    assert client.post("/api/ai/images/generate", headers=hdr(tok), json={"prompt": "x"}).status_code == 400
    assert client.post("/api/ai/images/generate", headers=hdr(tok), json={"prompt": "a solar farm", "model": "bad model;rm", "size": "1024x1024"}).status_code == 503
    # generate -> job -> file
    jid = client.post("/api/ai/images/generate", headers=hdr(tok), json={"prompt": "a solar farm", "model": "img-1", "n": 2}).json["job"]
    j = _wait(client, tok, jid)
    assert j["status"] == "done" and len(j["files"]) == 2
    assert client.get(f"/api/jobs/{jid}/file/0", headers=hdr(tok)).data.startswith(b"\x89PNG")
    # edit needs an image
    assert client.post("/api/ai/images/edit", headers=hdr(tok), data={"prompt": "add a river", "model": "img-1"}).status_code == 503
    r = client.post("/api/ai/images/edit", headers=hdr(tok), data={"prompt": "add a river", "model": "img-1", "image": (io.BytesIO(png), "a.png", "image/png")}, content_type="multipart/form-data")
    assert r.status_code == 200 and _wait(client, tok, r.json["job"])["status"] == "done"
    # wrong file type rejected
    r = client.post("/api/ai/images/edit", headers=hdr(tok), data={"prompt": "add a river", "model": "img-1", "image": (io.BytesIO(b"x"), "a.exe", "application/x-msdownload")}, content_type="multipart/form-data")
    assert r.status_code == 503
    # audio
    j = _wait(client, tok, client.post("/api/ai/audio/speech", headers=hdr(tok), json={"text": "Hello students", "model": "tts-1", "voice": "alloy"}).json["job"])
    assert j["status"] == "done" and j["files"][0]["kind"] == "audio"
    r = client.post("/api/ai/audio/transcriptions", headers=hdr(tok), data={"file": (io.BytesIO(b"abc"), "a.mp3", "audio/mpeg")}, content_type="multipart/form-data")
    assert r.json["text"] == "hello class"
    r = client.post("/api/ai/audio/music", headers=hdr(tok), json={"prompt": "afrobeat", "instrumental": False})
    j = _wait(client, tok, r.json["job"]); assert j["status"] == "done" and j["text"] == "la la"
    r = client.post("/api/ai/audio/dub", headers=hdr(tok), data={"target_language": "Shona", "file": (io.BytesIO(b"abc"), "a.wav", "audio/wav")}, content_type="multipart/form-data")
    j = _wait(client, tok, r.json["job"]); assert j["status"] == "done" and j["text"] == "Mhoro"
    r = client.post("/api/ai/audio/call-analysis", headers=hdr(tok), data={"criteria": "Greeted\nConfirmed", "file": (io.BytesIO(b"abc"), "a.wav", "audio/wav")}, content_type="multipart/form-data")
    assert r.json["result"]["qa_overall"] == 80


def test_caimex_provider_error_and_quota(client, monkeypatch):
    from fundo import caimex
    monkeypatch.setenv("CAIMEX_API_KEY", "test-key")

    def boom(*a, **k):
        raise caimex.CaimexError("The media service is busy. Try again in a minute.")
    monkeypatch.setattr(caimex, "transcribe", boom)
    tok = signup(client, "263789990052").json["token"]
    r = client.post("/api/ai/audio/transcriptions", headers=hdr(tok), data={"file": (io.BytesIO(b"abc"), "a.mp3", "audio/mpeg")}, content_type="multipart/form-data")
    assert r.status_code == 503 and "busy" in r.json["error"] and "test-key" not in r.get_data(as_text=True)
    # failed calls are not charged; once the voice allowance is used up the tool is blocked
    left = client.get("/api/me", headers=hdr(tok)).json["user"]["usage"]["voice"]["left"]
    assert left == 10
    store.add("263789990052", usage_voice=0) if False else None
    for _ in range(10):
        plans.consume("263789990052", "voice")
    r = client.post("/api/ai/audio/speech", headers=hdr(tok), json={"text": "Hello", "model": "tts-1"})
    assert r.status_code == 429 and r.json["limit"]


def test_chat_attachment_modes_and_suggestions(client, monkeypatch):
    seen = {}
    monkeypatch.setattr(llm, "complete", lambda system, user, fast=False, retries=3: (seen.update(system=system, user=user, fast=fast) or "Answer with $x^2$"))
    tok = signup(client, "263789990053").json["token"]
    r = client.post("/api/chat/attach", headers=hdr(tok), data={"file": (io.BytesIO(b"Quadratics: x^2 - 5x + 6 = 0"), "notes.txt", "text/plain")}, content_type="multipart/form-data")
    assert r.status_code == 200
    aid = r.json["id"]
    assert client.post("/api/chat/attach", headers=hdr(tok), data={"file": (io.BytesIO(b"MZ"), "x.exe", "application/x-msdownload")}, content_type="multipart/form-data").status_code == 400
    r = client.post("/api/chat", headers=hdr(tok), json={"messages": [{"role": "user", "content": "Solve this"}], "attachments": [aid], "mode": "deep"})
    assert r.status_code == 200 and "Quadratics" in seen["user"] and "verify" in seen["system"] and seen["fast"] is False
    other = signup(client, "263789990054").json["token"]                      # another student's file id is not readable
    client.post("/api/chat", headers=hdr(other), json={"messages": [{"role": "user", "content": "hi"}], "attachments": [aid]})
    assert "Quadratics" not in seen["user"]
    monkeypatch.setattr(llm, "complete_json", lambda *a, **k: [{"icon": "mock", "title": "Try a mock", "text": "Do a Maths mock today.", "to": "/app/mock"}] * 4)
    s = client.get("/api/suggestions", headers=hdr(tok)).json
    assert s["ai"] and len(s["items"]) == 4 and s["items"][0]["to"] == "/app/mock"


def test_library_request_notifies_student(client):
    from fundo import library
    tok = signup(client, "263789990055").json["token"]
    assert client.post("/api/library/request", headers=hdr(tok), json={"text": "Zebrology O Level notes please"}).status_code == 200
    mid = store.add_material(category="notes", board="ZIMSEC", level="olevel", grade="", subject="Zebrology", year="", paper="", title="Zebrology Notes Form 3", file="", sha256=None, uploader="owner", status="approved", url="https://x.test/z.pdf")
    assert mid
    n = client.get("/api/me", headers=hdr(tok)).json["notices"]
    assert any("Zebrology" in x["text"] and x.get("link") == "/app/library" for x in n)


def test_caimex_base_url_and_errors_not_hidden(client, monkeypatch):
    from fundo import caimex
    monkeypatch.setenv("CAIMEX_BASE_URL", "https://api.caimex.ai/v1/")
    assert caimex.base() == "https://api.caimex.ai"
    monkeypatch.setenv("CAIMEX_BASE_URL", "https://api.caimex.ai")
    assert caimex.base() == "https://api.caimex.ai"
    monkeypatch.setenv("CAIMEX_API_KEY", "sk-or-test")

    def rejected(*a, **k):
        raise caimex.CaimexError("The media service said (HTTP 400): model not found")
    monkeypatch.setattr(caimex, "speech", rejected)
    from fundo import media
    monkeypatch.setattr(media, "speak", lambda *a, **k: (_ for _ in ()).throw(AssertionError("must not fall back when a key is set")))
    tok = signup(client, "263789990056").json["token"]
    jid = client.post("/api/ai/audio/speech", headers=hdr(tok), json={"text": "Hello", "model": "x"}).json["job"]
    j = _wait(client, tok, jid)
    assert j["status"] == "error" and "HTTP 400" in j["error"]
