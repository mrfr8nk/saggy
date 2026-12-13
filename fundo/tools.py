"""Fundo's study tools for the agent (so the model can start a project PDF, quiz, image, voice reply, library lookup on its own)."""
from agent.tools.base import schema
from context import current_chat_id

from . import library, media, plans, send, store, study

HEAVY = {"preview", "browser", "create_tool", "delete_tool"}   # PRO features (shell, code and projects are open to every plan)


def _chat():
    c = current_chat_id.get()
    return None if c is None else str(c)


def _gate(feature):
    c = _chat()
    if c is None:
        return None, {"error": "No active chat"}
    ok, msg = plans.check(c, feature)
    return (c, None) if ok else (None, {"error": "LIMIT REACHED. Tell the student exactly this: " + msg})


def _send(c, path, caption=""):
    try:
        send.file(c, path, caption)
        return None
    except Exception as e:  # noqa: BLE001
        return {"error": f"Could not send the file: {e}"}


def generate_image(a):
    c, err = _gate("image")
    if err:
        return err
    try:
        p = media.generate_image(a.get("prompt", ""))
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}
    plans.consume(c, "image")
    return _send(c, p) or {"ok": True, "sent": p.name}


def make_project_pdf(a):
    c, err = _gate("pdf")
    if err:
        return err
    try:
        p = study.project_pdf(store.user(c), a["subject"], a.get("topic", ""))
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}
    plans.consume(c, "pdf")
    return _send(c, p, "📚 Your ZIMSEC school-based project") or {"ok": True, "sent": p.name}


def make_notebook_pdf(a):
    c, err = _gate("pdf")
    if err:
        return err
    try:
        p = study.notebook_pdf(store.user(c), a.get("board", "ZIMSEC"), a["subject"], a["topic"])
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}
    plans.consume(c, "pdf")
    return _send(c, p, "📓 Your revision notes") or {"ok": True, "sent": p.name}


def make_mock_exam_pdf(a):
    c, err = _gate("mock")
    if err:
        return err
    from . import bank
    board = "Cambridge" if str(a.get("board", "")).lower().startswith("cam") else "ZIMSEC"
    level = a.get("level") or "O-Level"
    real = bank.match_subject(a["subject"], board, level)
    if not real:
        return {"error": f"Unknown subject for {board} {level}. Available: {', '.join(study.exam_subjects(board, level))}"}
    spec = {"topics": a.get("topics") or [], "marks": a.get("marks") or 0, "mcq_only": bool(a.get("mcq_only")), "paper": a.get("paper", "")}
    try:
        q, s, info = study.mock_exam_pdf(store.user(c), board, level, real, spec=spec)
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}
    plans.consume(c, "mock")
    return _send(c, q, "🎓 Question paper") or _send(c, s, "✅ Marking scheme") or {"ok": True, **info}


def quiz(a):
    c, err = _gate("chat")
    if err:
        return err
    from agent import ask
    try:
        qs = study.quiz_questions(a["subject"], a.get("topic", ""), store.user(c)["grade"] or "Form 3", int(a.get("count", 5)))
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}
    score, log = 0, []
    for i, q in enumerate(qs, 1):
        r = ask.ask(c, f"Q{i}/{len(qs)}: {q['question']}"[:900], list("ABCD"), timeout=300, details=[o[:70] for o in q["options"]])
        if r.get("answer") is None:
            return {"stopped": True, "score": score, "note": "Student stopped answering."}
        good = r["answer"] == "ABCD"[q["answer"]]
        score += good
        log.append({"q": i, "correct": good, "answer": f"{'ABCD'[q['answer']]}) {q['options'][q['answer']]}", "explanation": q["explanation"]})
    return {"score": f"{score}/{len(qs)}", "results": log, "note": "Tell the student their score and briefly encourage them."}


def speak(a):
    c, err = _gate("voice")
    if err:
        return err
    try:
        p = media.speak(a["text"])
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}
    plans.consume(c, "voice")
    try:
        send.file(c, p, kind="audio")
    except Exception as e:  # noqa: BLE001
        return {"error": f"Could not send the audio: {e}"}
    return {"ok": True}


def library_search(a):
    rows = library.smart_search(a.get("query", ""), 8)
    if a.get("category"):
        rows = [r for r in rows if r["category"] == a["category"]] or rows
    return {"results": [{"id": r["id"], "title": r["title"], "category": r["category"], "board": r["board"], "subject": r["subject"], "year": r["year"]} for r in rows]
            or "nothing found: call request_material so the admin can add it"}


def request_material(a):
    c = _chat()
    if not c:
        return {"error": "No active chat"}
    rid = store.add_request(c, a.get("description", ""))
    from . import flows
    flows.notify_owners(f"📚 Material request #{rid} from {c}: {a.get('description', '')[:200]}\nAdd it with /addurl or by uploading, then /fulfil {rid}")
    return {"ok": True, "request_id": rid, "note": "Tell the student the admin has been notified and they'll get a message when it is added."}


def library_send(a):
    c = _chat()
    m = store.material(int(a["id"]))
    if not c or not m or m["status"] != "approved":
        return {"error": "No such material"}
    ok, msg = library.can_download(c)
    if not ok:
        return {"error": "LIMIT REACHED. Tell the student exactly this: " + msg}
    err = _send(c, library.path_of(m), m["title"][:200])
    if not err:
        library.count_download(c, m["id"])
    return err or {"ok": True}


def my_account(a):
    c = _chat()
    return {"summary": plans.usage_text(c)} if c else {"error": "No active chat"}


def _s(name, desc, props, req=()):
    return schema(name, desc, props, req)


TOOLS = {
    "generate_image": (_s("generate_image", "Create an image from a description and send it to the student (counts against their image limit).", {"prompt": {"type": "string"}}, ["prompt"]), generate_image),
    "make_project_pdf": (_s("make_project_pdf", "Write a full ZIMSEC school-based project (6 stages, 50 marks) as a branded PDF and send it. Takes 1-2 minutes.",
                            {"subject": {"type": "string"}, "topic": {"type": "string"}}, ["subject"]), make_project_pdf),
    "make_notebook_pdf": (_s("make_notebook_pdf", "Write exam-board revision notes on a topic as a PDF and send it.",
                             {"board": {"type": "string", "enum": ["ZIMSEC", "Cambridge"]}, "subject": {"type": "string"}, "topic": {"type": "string"}}, ["subject", "topic"]), make_notebook_pdf),
    "make_mock_exam_pdf": (_s("make_mock_exam_pdf", "Create ONE mock exam (and marking scheme) combining real past-paper questions from the question bank, filled up by AI when the bank is short. Sent as two PDFs.",
                              {"board": {"type": "string", "enum": ["ZIMSEC", "Cambridge"]}, "level": {"type": "string", "enum": ["Primary", "O-Level", "A-Level"]},
                               "subject": {"type": "string"}, "paper": {"type": "string", "description": "e.g. 'Paper 1'"},
                               "topics": {"type": "array", "items": {"type": "string"}}, "marks": {"type": "integer"}, "mcq_only": {"type": "boolean"}}, ["subject"]), make_mock_exam_pdf),
    "quiz": (_s("quiz", "Run an interactive multiple-choice quiz (tap-to-answer) with scoring.", {"subject": {"type": "string"}, "topic": {"type": "string"},
                                                                                                "count": {"type": "integer"}}, ["subject"]), quiz),
    "speak": (_s("speak", "Read text aloud as a WhatsApp voice note.", {"text": {"type": "string"}}, ["text"]), speak),
    "library_search": (_s("library_search", "Search the materials library (past papers, syllabuses, marking schemes, textbooks, notes).",
                          {"query": {"type": "string"}, "category": {"type": "string", "enum": list(library.CATEGORIES)}}), library_search),
    "request_material": (_s("request_material", "Ask the admin to add a book/paper/syllabus that is not in the library yet.", {"description": {"type": "string"}}, ["description"]), request_material),
    "library_send": (_s("library_send", "Send a library file (id from library_search) to the student.", {"id": {"type": "integer"}}, ["id"]), library_send),
    "my_account": (_s("my_account", "Show the student's plan, remaining usage, bonuses and credits.", {}), my_account),
}

KEYWORDS = (r"book|send me|i want|i need|find me|scheme|image|picture|draw|poster|project|notebook|notes|revision|mock|exam|paper|quiz|test me|practice|voice|read (it )?out|speak|audio|library|"
            r"syllabus|marking|textbook|past paper|plan|credit|usage|limit|account|upgrade")
