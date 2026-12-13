"""Question bank (the old bot's exam-question RAG): index library papers into questions, then compose exams from real past-paper questions."""
import difflib
import re
import threading
from pathlib import Path

from . import library, llm, store, study

EXTRACT_SYS = ("You extract exam questions from the text of a past paper. Return a JSON array. Each item: "
               '{"qnum": int, "text": full question text with its sub-parts (a)(b)(c), "marks": int (total, 1 if unknown), '
               '"qtype": "mcq|structured|essay|calculation", "topic": short syllabus topic, "a": "", "b": "", "c": "", "d": "", "answer": "" }. '
               "For multiple choice put the options in a-d and the correct letter in answer only if the paper shows it. Skip instructions, cover pages and "
               "page headers. Never invent questions. Keep the original wording.")


def pdf_text(path: Path, limit_pages: int = 40) -> str:
    try:
        from pypdf import PdfReader
        r = PdfReader(str(path))
        return "\n".join((pg.extract_text() or "") for pg in r.pages[:limit_pages])
    except Exception as e:  # noqa: BLE001
        print(f"[bank] cannot read {path.name}: {e!r}")
        return ""


def _chunks(text: str, size: int = 5500) -> list[str]:
    out, cur = [], ""
    for para in re.split(r"\n(?=\s*\d{1,2}[.)]?\s)", text):
        if len(cur) + len(para) > size and cur:
            out.append(cur)
            cur = ""
        cur += para + "\n"
    return out + ([cur] if cur.strip() else [])


def index_material(mid: int) -> int:
    """Extract the questions of one library paper into the bank. Returns how many new questions were added."""
    m = store.material(mid)
    if not m or m["category"] != "paper":
        return 0
    try:
        text = pdf_text(library.path_of(m))
    except Exception as e:  # noqa: BLE001
        print(f"[bank] #{mid}: {e!r}")
        return 0
    if len(text.strip()) < 300:                       # scanned paper: let Gemini read it
        try:
            from agent import vision
            text = vision.analyze(library.path_of(m), "Transcribe every exam question in this document in order, with marks. Plain text only.")
        except Exception as e:  # noqa: BLE001
            print(f"[bank] #{mid}: scanned paper not readable: {e!r}")
            return 0
    parts = study._parallel([(lambda c=c: llm.complete_json(EXTRACT_SYS, f"Paper: {m['subject']} {m['year']} {m['paper']}\n\n{c}")) for c in _chunks(text)[:10]], workers=4)
    n = 0
    for batch in parts:
        for q in batch if isinstance(batch, list) else []:
            if not isinstance(q, dict) or len(str(q.get("text", ""))) < 12:
                continue
            ok = store.add_question(board=m["board"], level=m["level"], subject=m["subject"], year=m["year"], paper=m["paper"], source=mid,
                                    qnum=int(q.get("qnum") or 0), text=str(q["text"])[:3000], qtype=str(q.get("qtype", "structured"))[:12],
                                    a=str(q.get("a", "")), b=str(q.get("b", "")), c=str(q.get("c", "")), d=str(q.get("d", "")), answer=str(q.get("answer", ""))[:1500],
                                    explanation="", marks=max(1, int(q.get("marks") or 1)), topic=str(q.get("topic", ""))[:60])
            n += bool(ok)
    return n


def index_in_background(mid: int) -> None:
    threading.Thread(target=lambda: _safe(index_material, mid), daemon=True, name=f"index-{mid}").start()


def _safe(fn, *a):
    try:
        fn(*a)
    except Exception as e:  # noqa: BLE001
        print(f"[bank] background job failed: {e!r}")


def index_all(limit: int = 50) -> int:
    total = 0
    for m in store.materials("approved", category="paper", limit=limit):
        total += index_material(m["id"])
    return total


# ---- composing exams -------------------------------------------------------------------------------------------------------
def match_subject(name: str, board: str, level: str) -> str | None:
    subs = study.exam_subjects(board, level)
    hit = difflib.get_close_matches(name.strip().title(), subs, n=1, cutoff=0.5) or [s for s in subs if name.lower() in s.lower()][:1]
    return hit[0] if hit else None


def parse_request(text: str, defaults: dict) -> dict:
    """Free text ('maths paper 1 algebra and graphs, 50 marks') -> spec dict. Falls back to defaults when the AI is unavailable."""
    spec = dict(defaults)
    try:
        j = llm.complete_json('Extract an exam request. Return JSON: {"board": "ZIMSEC|Cambridge", "level": "Primary|O-Level|A-Level", "subject": str, '
                              '"paper": "e.g. Paper 1 or empty", "topics": [str], "marks": int or 0, "mcq_only": bool, "year": "" }. Use empty values when not stated.',
                              text, fast=True)
        if isinstance(j, dict):
            spec.update({k: v for k, v in j.items() if v not in ("", None, [], 0)})
    except Exception as e:  # noqa: BLE001
        print(f"[bank] request parse fallback: {e!r}")
        spec["subject"] = spec.get("subject") or text.split(",")[0][:40]
    spec["board"] = "Cambridge" if str(spec.get("board", "")).lower().startswith("cam") else "ZIMSEC"
    lv = str(spec.get("level", "")).lower()
    spec["level"] = "A-Level" if lv.startswith("a") else "Primary" if lv.startswith("p") else "O-Level"
    return spec


def compose(spec: dict) -> dict:
    """Build one exam. Real past-paper questions from the bank first, AI-written questions only to fill the gap.
    -> {"title", "meta", "questions": [{n, text, marks, qtype, options, answer, source}], "total", "from_bank", "generated"}"""
    board, level, subject = spec["board"], spec["level"], spec["subject"]
    papers = study.exam_papers(board, level, subject)
    want_paper = str(spec.get("paper", "")).lower()
    paper = next((p for p in papers if want_paper and want_paper in p.get("name", "").lower()), papers[0] if papers else {"name": "Paper 1", "marks": 100, "duration": ""})
    total = int(spec.get("marks") or min(int(paper.get("marks") or 60), 100))
    topics = [t for t in (spec.get("topics") or []) if t]
    pool = []
    for t in topics or [None]:
        pool += store.questions(subject=subject, level=level, board=board, topic=t, qtype="mcq" if spec.get("mcq_only") else None, year=spec.get("year") or None, limit=60)
    seen, picked, marks = set(), [], 0
    for q in pool:
        if q["id"] in seen or marks + q["marks"] > total + 2:
            continue
        seen.add(q["id"])
        picked.append(q)
        marks += q["marks"]
        if marks >= total:
            break
    out = [{"text": q["text"], "marks": q["marks"], "qtype": q["qtype"], "options": [q[k] for k in "abcd" if q[k]], "answer": q["answer"],
            "source": f"{q['year']} {q['paper']}".strip() or "past paper"} for q in picked]
    gap = total - marks
    generated = 0
    gen_error = None
    if gap >= 4:
        try:
            for q in _generate(spec, paper, gap, topics):
                out.append({**q, "source": "Fundo AI"})
                generated += 1
        except RuntimeError as e:                       # AI busy: still give a (shorter) exam if the bank had questions
            gen_error = e
    if not out:
        raise gen_error or RuntimeError("I couldn't build that exam right now. Please try again.")
    for i, q in enumerate(out, 1):
        q["n"] = i
    return {"title": f"{subject} — {paper.get('name', 'Paper 1')}", "paper": paper, "questions": out, "total": sum(q["marks"] for q in out),
            "from_bank": len(picked), "generated": generated}


def _generate(spec, paper, marks: int, topics) -> list[dict]:
    sys = ("You are a senior ZIMSEC/Cambridge examiner. Write ORIGINAL exam questions in the style of real papers, with correct answers. Zimbabwe uses Forms 1-6. " + study.MATH + " "
           'Return a JSON array of {"text": str (with sub-parts (a)(b) when suitable), "marks": int, "qtype": "mcq|structured|essay|calculation", '
           '"options": [4 strings, only for mcq], "answer": "model answer / marking points with mark allocation"}.')
    data = llm.complete_json(sys, f"{spec['board']} {spec['level']} {spec['subject']} {paper.get('name', '')} ({paper.get('type', '')}). "
                                  f"Topics: {', '.join(topics) or 'whole syllabus'}. Total marks needed: exactly {marks}."
                                  + (" Multiple choice only, 1 mark each." if spec.get("mcq_only") else ""))
    out, got = [], 0
    for q in data if isinstance(data, list) else []:
        try:
            mk = max(1, int(q["marks"]))
            if got + mk > marks + 2:
                continue
            out.append({"text": str(q["text"]), "marks": mk, "qtype": str(q.get("qtype", "structured")), "options": [str(o) for o in q.get("options", [])][:4], "answer": str(q.get("answer", ""))})
            got += mk
        except (KeyError, ValueError, TypeError):
            continue
    return out


def fill_answers(exam: dict) -> None:
    """Questions pulled from papers often have no marking points; have the AI write them in one call."""
    missing = [q for q in exam["questions"] if len(q.get("answer", "")) < 3]
    if not missing:
        return
    try:
        data = llm.complete_json('You are a ZIMSEC/Cambridge examiner. For each numbered question write the correct answer / marking points with mark allocation. '
                                 'Return a JSON object {"1": "answer", "2": "answer", ...} keyed by the question number. Keep each answer short.',
                                 "\n\n".join(f"Q{q['n']} [{q['marks']}]: {q['text']}" + ("\n" + "\n".join(f"{'ABCD'[i]}) {o}" for i, o in enumerate(q["options"])) if q["options"] else "") for q in missing))
        data = data if isinstance(data, dict) else {}
    except RuntimeError as e:                           # the paper is still useful without model answers
        print(f"[bank] answers unavailable: {e}")
        data = {}
    for q in missing:
        q["answer"] = str(data.get(str(q["n"])) or "Marking points unavailable for this question: check with your teacher.")
