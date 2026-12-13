"""Fundo's WhatsApp conversation flows: welcome + onboarding, menu, study tools, library, plans/payments, referral, admin.

`handle(bot, m, text)` is called first for every message; it returns True when it consumed the message. Taps on menu rows arrive as
'/fd <action>'. Short multi-step dialogues keep their place in memory (`STATE`); they expire after 15 minutes.
"""
import json
import re
from types import SimpleNamespace as NS
import tempfile
import threading
import time
from pathlib import Path

import wa
import wa_state
from agent import ask, vision
from settings import BOT_PHONE, DATA_DIR, OWNER_IDS, PAY_ACCOUNT_NAME, PAY_ECOCASH_NUMBER, norm_id

from . import bank, library, media, mongo, payments, plans, send, store, study, theme
from .textclean import plain

MOCK_RX = re.compile(r"\b(mock|practice (exam|paper|test)|exam paper|test paper|exam for)\b")
GEN_RX = re.compile(r"\b(make|create|generate|set|prepare|build|compose|combine|write)\b|\bmock\b")
BOOK_RX = re.compile(r"\b(books?|textbooks?|past ?papers?|papers?|marking ?schemes?|syllabus(es)?|notes|novels?|set ?books?|pdf)\b")
VERB_RX = re.compile(r"\b(want|need|send|give|get|download|find|have|looking for|share|show|got)\b")
MAT_SUBJECTS: dict = json.loads((Path(__file__).parent / "data" / "mat_subjects.json").read_text(encoding="utf-8"))
SCHOOLS: list[str] = json.loads((Path(__file__).parent / "data" / "schools.json").read_text(encoding="utf-8"))
STATE: dict[str, dict] = {}
TTL = 900

MENU_ROWS = [
    ("fd:chat", "Chat with Fundo AI", "Ask anything, any subject"), ("fd:image", "Generate image", "Describe it, I draw it"),
    ("fd:project", "Project PDF", "ZIMSEC school-based project"), ("fd:notebook", "AI Notebook", "Revision notes PDF"),
    ("fd:mock", "Mock exam", "Practice paper + marking scheme"), ("fd:quiz", "Flash quiz", "Test yourself"),
    ("fd:library", "Library", "Papers, syllabuses, textbooks"), ("fd:voice", "Voice reply", "I read my answer out"),
    ("fd:build", "Build apps", "Websites and apps (Pro)"), ("fd:account", "Account and plans", "Usage, upgrade, invite"),
]
OWNER_CMDS = {"payments", "approvepay", "rejectpay", "addurl", "importjson", "importmongo", "syncmongo", "index", "bank", "requests", "fulfil", "stats", "broadcast", "grant", "gift", "block", "unblock", "unlimited", "pending", "approve", "reject", "users"}
USER_CMDS = {"plans", "upgrade", "usage", "invite", "redeem", "support", "speak", "about", "account", "profile", "cancel", "fd", "weblink"}


def owners() -> list[str]:
    return sorted({norm_id(o) for o in OWNER_IDS})


def _state(chat) -> dict | None:
    s = STATE.get(chat)
    if s and time.time() - s["ts"] > TTL:
        STATE.pop(chat, None)
        return None
    return s


def _set(chat, step, **kw):
    STATE[chat] = {"step": step, "ts": time.time(), **kw}


NUM_MENU = [  # (number shown to the student, action)
    ("💬", "Chat with Fundo AI", "chat"), ("🖼️", "Generate images", "image"), ("📚", "Full project PDF (ZIMSEC)", "project"), ("📓", "AI Notebook (revision notes)", "notebook"),
    ("🎓", "Mock exam generator", "mock"), ("❓", "Flash quiz", "quiz"), ("📖", "Study materials library", "library"), ("📜", "Syllabuses", "lib:syllabus"),
    ("📄", "Past exam papers", "lib:paper"), ("✅", "Marking schemes", "lib:marking"), ("📘", "Textbooks", "lib:textbook"), ("🎧", "Voice reply", "voice"),
    ("💻", "Build apps and run code", "build"), ("📊", "Usage and credits", "usage"), ("⬆️", "Upgrade plan", "upgrade"), ("👤", "Account and settings", "account"),
    ("📤", "Upload materials (earn rewards)", "upload"), ("ℹ️", "About", "about")]


def menu_text(intro: str = "") -> str:
    lines = [f"*{theme.NAME}* — {theme.TAGLINE}", intro or "Reply with a *number*, tap the menu, or just type what you need.", ""]
    lines += [f"*{i}.* {ic} {name}" for i, (ic, name, _) in enumerate(NUM_MENU, 1)]
    lines += ["", "💡 _Try: \"send me the Form 3 maths textbook\" or \"mock exam maths paper 1 algebra\"_"]
    return "\n".join(lines)[:1020]


def send_menu(bot, chat, intro: str = "") -> None:
    _set(chat, "menu")
    bot.wa.send_list(chat, menu_text(intro), "Open menu", MENU_ROWS, title="Fundo menu")


def notify_owners(text: str) -> None:
    try:
        from bot import current_bot
        b = current_bot()
    except Exception as e:  # noqa: BLE001
        return print(f"[fundo] no bot to notify owners: {e!r}")
    for o in owners():
        try:
            b.deliver(o, text)
        except Exception as e:  # noqa: BLE001
            print(f"[fundo] owner notify failed: {e!r}")


def limit_reply(bot, chat, msg: str) -> None:
    bot.reply(chat, msg)
    try:
        bot.wa.send_buttons(chat, "Keep going without waiting:", [("fd:upgrade", "⬆️ Upgrade"), ("fd:invite", "🎁 Invite friends"), ("fd:plans", "⭐ Compare plans")])
    except Exception as e:  # noqa: BLE001
        print(f"[fundo] limit buttons failed: {e!r}")


def after_chat(bot, chat) -> None:
    """After a counted chat: warn FREE students when they are nearly out."""
    w = plans.low_usage_warning(chat)
    if w:
        bot.reply(chat, w)
        bot.wa.send_buttons(chat, "Upgrade in one minute:", [("fd:upgrade", "⬆️ Upgrade"), ("fd:invite", "🎁 Earn free chats")])


def _guard(bot, chat, feature) -> bool:
    ok, msg = plans.check(chat, feature)
    if not ok:
        limit_reply(bot, chat, msg)
    return ok


def _busy(bot, chat, text):
    try:
        bot.wa.send_text(chat, text, preview_url=False)
    except Exception as e:  # noqa: BLE001
        print(f"[fundo] status failed: {e!r}")


# ---- onboarding ------------------------------------------------------------------------------------------------------
def welcome(bot, m, text: str) -> None:
    chat = m.chat_id
    store.user(chat)
    code = re.search(r"\bFUN[A-Z0-9]{5}\b", text.upper())
    if code:
        store.update(chat, pending_referral=code.group())
    try:
        mid = wa.get_client().upload_media(Path(__file__).parent / "assets" / "logo.png", "image/png")
        bot.wa.send_media(chat, "image", media_id=mid)
    except Exception as e:  # noqa: BLE001
        print(f"[fundo] logo failed: {e!r}")
    bot.wa.send_buttons(chat, theme.WELCOME, [("fd:accept", "✅ Accept"), ("fd:about", "ℹ️ About")])


def _ask_level(bot, chat):
    bot.wa.send_list(chat, "📚 Which level are you at?", "Choose level", [(f"fd:lvl:{k}", lab) for k, lab, _ in study.LEVELS])


def onboarding(bot, chat, text: str, action: str) -> bool:
    s = _state(chat) or {}
    if action == "accept":
        u = store.user(chat)
        if not u["welcomed"]:
            store.update(chat, welcomed=1)
            ref = plans.apply_referral(chat, u["pending_referral"])
            if ref:
                bot.deliver(ref, f"🎉 A friend joined {theme.NAME} with your link! You earned +5 chats, +2 images and +1 PDF.")
            store.new_referral_code(chat)
        _set(chat, "name")
        bot.reply(chat, "👋 Welcome! First, what is your *name*?")
        return True
    if action.startswith("lvl:"):
        key = action[4:]
        lab, grades = next(((lb, g) for k, lb, g in study.LEVELS if k == key), (None, None))
        if not lab:
            return True
        store.update(chat, level_type=key, level_label=lab)
        _set(chat, "grade", grades=grades)
        bot.wa.send_list(chat, "🎓 Which grade/form are you in?", "Choose", [(f"fd:grade:{i}", g) for i, g in enumerate(grades)])
        return True
    if action.startswith("grade:") and s.get("grades"):
        store.update(chat, grade=s["grades"][int(action[6:])])
        _set(chat, "school")
        bot.reply(chat, "🏫 Type the *name of your school* (I'll search for it), or send *skip*.")
        return True
    if action.startswith("sch:") and s.get("schools"):
        store.update(chat, school=s["schools"][int(action[4:])].title())
        return _finish_onboarding(bot, chat)
    step = s.get("step")
    if step == "name":
        store.update(chat, name=re.sub(r"\s+", " ", text)[:40])
        _ask_level(bot, chat)
        return True
    if step == "school":
        if text.lower() in ("skip", "none", "-"):
            return _finish_onboarding(bot, chat)
        q = [w for w in re.findall(r"\w+", text.lower()) if len(w) > 1]
        hits = [x for x in SCHOOLS if q and all(w in x.lower() for w in q)][:9]
        if not hits:
            store.update(chat, school=text[:60])
            return _finish_onboarding(bot, chat)
        _set(chat, "school_pick", schools=hits)
        bot.wa.send_list(chat, "🔎 Is your school one of these?", "Pick school", [(f"fd:sch:{i}", h.title()[:24], h.title()[:72]) for i, h in enumerate(hits)] + [("fd:sch_none", "None of these")])
        return True
    if action == "sch_none":
        _set(chat, "school")
        bot.reply(chat, "No problem, type your school's name again, or send *skip*.")
        return True
    return False


def _finish_onboarding(bot, chat) -> bool:
    STATE.pop(chat, None)
    u = store.user(chat)
    bot.reply(chat, f"✅ All set, *{u['name']}*! {u['level_label']} · {u['grade']}" + (f" · {u['school']}" if u["school"] else "") + "\nSend *profile* any time to change this.")
    send_menu(bot, chat)
    return True


# ---- menu actions ----------------------------------------------------------------------------------------------------
def action(bot, m, act: str) -> bool:
    chat = m.chat_id
    if act == "menu":
        send_menu(bot, chat)
    elif act == "chat":
        bot.reply(chat, "💬 Go ahead, ask me anything. Send a photo of a question, a voice note, or a PDF and I'll help.")
    elif act == "image":
        if _guard(bot, chat, "image"):
            _set(chat, "image")
            bot.reply(chat, "🖼️ Describe the image you want (e.g. *a diagram of the water cycle, colourful, for Grade 5*).")
    elif act in ("project", "notebook"):
        if _guard(bot, chat, "pdf"):
            _set(chat, act)
            ex = "Geography - Water pollution" if act == "project" else "Biology - Photosynthesis"
            bot.reply(chat, f"{'📚' if act == 'project' else '📓'} Send the *subject and topic*, like: *{ex}*\n(For Cambridge, add the word Cambridge.)")
    elif act == "mock":
        if _guard(bot, chat, "mock"):
            bot.wa.send_buttons(chat, "🎓 *Mock exam generator*\nI combine real past-paper questions into one exam, with a marking scheme.\n\n"
                                      "✍️ Describe it (e.g. _Maths paper 1, algebra and graphs, 50 marks_) or pick from the lists.",
                                [("fd:mockreq", "✍️ Describe it"), ("fd:mockpick", "📋 Pick from list")])
    elif act == "mockreq":
        _set(chat, "mockreq")
        bot.reply(chat, "✍️ Tell me the exam you want: *subject, paper, topics, marks*. Example:\n_Physics paper 2, electricity and waves, 60 marks_\n(Add *Cambridge* or *A level* if needed.)")
    elif act == "mockpick":
        _set(chat, "mock_board")
        bot.wa.send_buttons(chat, "🎓 Which exam board?", [(f"fd:mb:{b}", b) for b in study.boards()][:3])
    elif act == "quiz":
        _set(chat, "quiz")
        bot.reply(chat, "❓ Send the *subject and topic* for your quiz, like: *Mathematics - Algebra*")
    elif act == "library":
        bot.wa.send_list(chat, "📚 What are you looking for?", "Choose", [(f"fd:lib:{k}", v) for k, v in library.CATEGORIES.items()] + [("fd:upload", "Upload a file", "Share and earn rewards")])
    elif act == "voice":
        _set(chat, "speak")
        bot.reply(chat, "🎧 Send the text you want me to read out, or just ask me a question and add *voice* at the end.")
    elif act == "build":
        extra = "" if plans.builder_allowed(chat) else "\n🔒 Live preview links and web browsing are part of *PRO* ($10/month): send *plans*."
        bot.reply(chat, "💻 *Build apps and run code.* Tell me what you need (e.g. _a website for my school's maths club_, _convert this file_, _a script that marks my quiz_) "
                        "and I'll do it and send you the result." + extra)
    elif act in ("account", "usage"):
        bot.reply(chat, plans.usage_text(chat))
        bot.wa.send_buttons(chat, "What next?", [("fd:plans", "⭐ Plans"), ("fd:invite", "🎁 Invite friends"), ("fd:upgrade", "⬆️ Upgrade")])
    elif act == "plans":
        bot.reply(chat, plans.plans_text())
        bot.wa.send_buttons(chat, "Ready to upgrade?", [("fd:upgrade", "⬆️ Upgrade"), ("fd:menu", "Menu")])
    elif act == "upgrade":
        rows = [(f"fd:buy:{n}", f"{n} - ${p['price']}/mo", f"{plans._fmt(p['chat'][0])} chats · {plans._fmt(p['image'][0])} images") for n, p in plans.PLANS.items() if p["price"]]
        bot.wa.send_list(chat, "⬆️ Choose a plan (30 days). Pay with EcoCash.", "Choose plan", rows)
    elif act.startswith("buy:"):
        plan = act[4:]
        if plan in plans.PLANS and plans.PLANS[plan]["price"]:
            if payments.enabled():
                _set(chat, "pay", plan=plan)
                bot.wa.send_buttons(chat, f"💳 *{plan}* — ${plans.PLANS[plan]['price']} for 30 days.\nSend the *EcoCash number* to pay from (e.g. 0771234567) and I'll push the payment prompt to that phone.\n\n"
                                          "Prefer to pay manually and send proof?", [(f"fd:manual:{plan}", "📸 Send proof instead")])
            else:
                action(bot, m, f"manual:{plan}")
    elif act.startswith("manual:"):
        plan = act[7:]
        if plan in plans.PLANS and plans.PLANS[plan]["price"]:
            _set(chat, "proof", plan=plan)
            to = (f"EcoCash *{PAY_ECOCASH_NUMBER}*" + (f" ({PAY_ACCOUNT_NAME})" if PAY_ACCOUNT_NAME else "")) if PAY_ECOCASH_NUMBER else "the number the admin gives you (send *support*)"
            bot.reply(chat, f"💳 *{plan}* — ${plans.PLANS[plan]['price']} for 30 days.\n\n1️⃣ Send ${plans.PLANS[plan]['price']} to {to}\n2️⃣ Send me the *screenshot of the payment* here\n"
                            "3️⃣ The admin checks it and activates your plan (usually within a few minutes).\n\nSend *cancel* to stop.")
    elif act == "invite":
        code = store.new_referral_code(chat)
        link = f"https://wa.me/{BOT_PHONE}?text={code}" if BOT_PHONE else ""
        bot.reply(chat, f"🎁 *Invite friends, earn rewards!*\nYou get +5 chats, +2 images and +1 PDF for every friend who joins with your code.\n\nYour code: *{code}*\n"
                        + (f"Share this link: {link}" if link else "Tell them to message me and send your code as their first message."))
    elif act == "about":
        bot.reply(chat, f"🤖 *{theme.NAME}* — {theme.TAGLINE}\n👨‍💻 Created by {theme.CREATOR}\n🤝 Co-owner: {theme.PARTNER}\n🌐 {theme.SITE}\n📢 {theme.CHANNEL_URL}")
    elif act == "profile":
        _set(chat, "name")
        bot.reply(chat, "✏️ Let's update your profile. What is your *name*?")
    elif act == "upload":
        _set(chat, "upload")
        bot.reply(chat, "📤 Send the PDF (or image) now. Add a caption like *Maths P1 2023 ZIMSEC*. Every 3 approved uploads earn a bonus!")
    elif act.startswith("lib:"):                                  # Fundo's library: category > level > grade > subject > file
        cat = act[4:]
        _set(chat, "libbrowse", cat=cat)
        have = store.count_materials().get("approved", 0)
        bot.wa.send_list(chat, f"📚 *{library.CATEGORIES.get(cat, cat)}*\nChoose your level, or just type what you need (e.g. _2022 maths paper 1_)." + ("" if have else "\n_The library is still being filled: if something is missing I'll request it for you._"),
                         "Choose level", [(f"fd:ll:{cat}:{k}", lab) for k, lab, _ in study.LEVELS])
    elif act.startswith("ll:"):
        _, cat, lvl = act.split(":")
        label_, grades = next(((lb, g) for k, lb, g in study.LEVELS if k == lvl), (lvl, []))
        if lvl == "alevel":
            _lib_subjects(bot, chat, cat, lvl, "", 0)
        else:
            _set(chat, "libbrowse", cat=cat, lvl=lvl, grades=grades)
            bot.wa.send_list(chat, f"🎓 {label_}: which grade/form?", "Choose", [(f"fd:lg:{i}", g) for i, g in enumerate(grades)] + ([("fd:lg:all", "All grades")] if len(grades) < 10 else []))
    elif act.startswith("lg:"):
        s_ = _state(chat) or {}
        if "cat" in s_ and "lvl" in s_:
            grade = "" if act[3:] == "all" else s_["grades"][int(act[3:])]
            _lib_subjects(bot, chat, s_["cat"], s_["lvl"], grade, 0)
    elif act.startswith("lpg:"):
        s_ = _state(chat) or {}
        if "cat" in s_:
            _lib_subjects(bot, chat, s_["cat"], s_["lvl"], s_.get("grade", ""), int(act[4:]))
    elif act.startswith("lsub:"):
        s_ = _state(chat) or {}
        if s_.get("subjects"):
            _lib_files(bot, chat, s_, s_["subjects"][int(act[5:])], 0)
    elif act.startswith("lmore:"):
        s_ = _state(chat) or {}
        if s_.get("subject"):
            _lib_files(bot, chat, s_, s_["subject"], int(act[6:]))
    elif act.startswith("mat:"):
        _send_material(bot, chat, int(act[4:]))
    elif act.startswith("mb:"):
        b = act[3:]
        _set(chat, "mock_level", board=b)
        bot.wa.send_buttons(chat, "Which level?", [(f"fd:ml:{l}", l) for l in study.exam_levels(b)][:3])
    elif act.startswith("ml:"):
        s = _state(chat) or {}
        _subject_page(bot, chat, s.get("board", "ZIMSEC"), act[3:], 0)
    elif act.startswith("mp:"):
        _, page = act.split(":")[0], int(act.split(":")[1])
        s = _state(chat) or {}
        _subject_page(bot, chat, s.get("board"), s.get("level"), page)
    elif act.startswith("ms:"):
        s = _state(chat) or {}
        subs = study.exam_subjects(s.get("board"), s.get("level"))
        subject = subs[int(act[3:])]
        papers = study.exam_papers(s["board"], s["level"], subject)
        _set(chat, "mock_paper", board=s["board"], level=s["level"], subject=subject, papers=papers)
        bot.wa.send_list(chat, f"📄 {subject}: which paper?", "Choose paper", [(f"fd:mq:{i}", (p.get("name") or "Paper")[:24], f"{p.get('type', '')} {p.get('duration', '')}".strip()[:70]) for i, p in enumerate(papers[:10])])
    elif act.startswith("mq:"):
        s = _state(chat) or {}
        if s.get("papers"):
            _run_mock(bot, m, s, s["papers"][int(act[3:])])
    else:
        return False
    return True


def _subject_page(bot, chat, board, level, page):
    subs = study.exam_subjects(board, level)
    _set(chat, "mock_subject", board=board, level=level)
    per = 8 if len(subs) > 10 else 10
    chunk = subs[page * per:(page + 1) * per]
    rows = [(f"fd:ms:{page * per + i}", s[:24]) for i, s in enumerate(chunk)]
    if (page + 1) * per < len(subs):
        rows = rows[:9] + [(f"fd:mp:{page + 1}", "More subjects ➡️")] if len(rows) == 10 else rows + [(f"fd:mp:{page + 1}", "More subjects ➡️")]
    bot.wa.send_list(chat, f"📚 {board} {level}: choose a subject", "Choose subject", rows[:10])


def _lib_subjects(bot, chat, cat, lvl, grade, page):
    """Subjects that have files for this category/level/grade; falls back to the syllabus subject list so students can still request one."""
    have = store.material_subjects(cat, lvl, grade or None)
    from_db = bool(have)
    full = MAT_SUBJECTS.get(lvl, [])                 # the old Fundo subject list for this level, so every subject is always reachable
    low = {x.lower() for x in have}
    subs = have + [x for x in full if x.lower() not in low]
    per = 9
    chunk = subs[page * per:(page + 1) * per]
    rows = [(f"fd:lsub:{page * per + i}", ("✅ " if x.lower() in low else "") + x[:21]) for i, x in enumerate(chunk)]
    if (page + 1) * per < len(subs):
        rows.append((f"fd:lpg:{page + 1}", "More subjects ➡️"))
    _set(chat, "libbrowse", cat=cat, lvl=lvl, grade=grade, subjects=subs)
    where = f"{dict((k, lb) for k, lb, _ in study.LEVELS)[lvl]}{' · ' + grade if grade else ''}"
    bot.wa.send_list(chat, f"📖 *{library.CATEGORIES.get(cat, cat)}* · {where}\n" + ("Pick a subject (✅ = has files):" if from_db else "Nothing uploaded for this yet. Pick a subject and I'll request it for you:"), "Choose subject", rows)


def _lib_files(bot, chat, s_, subject, offset=0):
    rows = store.materials("approved", category=s_["cat"], level=s_["lvl"], grade=s_.get("grade") or None, subject=subject, limit=150)
    if not rows:
        rid = store.add_request(chat, f"{s_['cat']} {s_['lvl']} {s_.get('grade', '')} {subject}".strip())
        notify_owners(f"📚 Material request #{rid} from {chat}: {s_['cat']} / {s_['lvl']} / {s_.get('grade') or 'any grade'} / {subject}\n/addurl or upload it, then /fulfil {rid}")
        return bot.reply(chat, f"🔎 No *{subject}* files here yet. I've asked the admin to add it (ref #{rid}) and I'll message you when it's ready.")
    _lib_list(bot, chat, rows, f"📄 *{subject}* · {library.CATEGORIES.get(s_['cat'], s_['cat'])}", keep=s_)


def _sort_key(r):
    return (-int(re.sub(r"\D", "", str(r.get("year") or "0")) or 0), r.get("paper") or "", r.get("title") or "")


def _lib_list(bot, chat, rows, heading: str = "📚 Here's what I found", keep: dict | None = None):
    """Numbered list of EVERY matching resource (split across messages when long). The student replies with a number, or several."""
    rows = sorted(rows, key=_sort_key)[:150]
    lines = [f"*{i}.* {r['title'] or library.label(r)}" + (f" _({r['year']})_" if r["year"] and r["year"] not in (r["title"] or "") else "") for i, r in enumerate(rows, 1)]
    chunks, cur = [], ""
    for ln in lines:
        if len(cur) + len(ln) > 3300:
            chunks.append(cur)
            cur = ""
        cur += ln + "\n"
    chunks.append(cur)
    for i, c in enumerate(chunks):
        bot.reply(chat, (f"{heading} ({len(rows)} files)\n\n" if i == 0 else "") + c.rstrip())
    bot.reply(chat, "👆 Reply with the *number* to get the file (or several, like *1 3 5*). Send *menu* to go back.")
    _set(chat, "libpick", ids=[r["id"] for r in rows], **{k: v for k, v in (keep or {}).items() if k not in ("step", "ts", "ids")})


def _pick_numbers(bot, chat, text, s_) -> bool:
    ids = s_["ids"]
    nums = [int(n) for n in re.findall(r"\d+", text)]
    good = [ids[n - 1] for n in dict.fromkeys(nums) if 1 <= n <= len(ids)]
    if not good:
        bot.reply(chat, f"Please reply with a number from 1 to {len(ids)}.")
        return True
    for mid in good[:5]:
        _send_material(bot, chat, mid)
    if len(good) > 5:
        bot.reply(chat, "I sent the first 5. Reply with more numbers for the rest.")
    _set(chat, "libpick", **{k: v for k, v in s_.items() if k not in ("step", "ts")})        # stay in the list so they can take another
    return True


def _send_material(bot, chat, mid: int):
    mat = store.material(mid)
    if not mat or mat["status"] != "approved":
        return bot.reply(chat, "That file isn't available any more.")
    ok, msg = library.can_download(chat)
    if not ok:
        return bot.reply(chat, msg)
    try:
        send.file(chat, library.path_of(mat), caption=mat["title"][:200])
        library.count_download(chat, mid)
    except Exception as e:  # noqa: BLE001
        print(f"[library] send failed: {e!r}")
        bot.reply(chat, "I couldn't send that file right now. Please try again.")


# ---- long jobs ---------------------------------------------------------------------------------------------------------
def _split_subject(text: str) -> tuple[str, str]:
    parts = re.split(r"\s*[-–—:,]\s*", text.strip(), maxsplit=1)
    return parts[0].strip()[:60], (parts[1].strip()[:100] if len(parts) > 1 else "")


def _run_project(bot, chat, text, kind):
    subject, topic = _split_subject(text)
    u = store.user(chat)
    board = "Cambridge" if re.search(r"cambridge|igcse|caie", text, re.I) else "ZIMSEC"
    subject = re.sub(r"cambridge|igcse|caie|zimsec", "", subject, flags=re.I).strip() or subject
    _busy(bot, chat, "📝 Working on it. This takes about 1-2 minutes, I'll send the PDF here. You can keep chatting meanwhile." if kind == "project" else "📓 Writing your notes… about a minute.")
    try:
        if kind == "project":
            path = study.project_pdf(u, subject, topic)
        else:
            path = study.notebook_pdf(u, board, subject, topic or subject)
    except Exception as e:  # noqa: BLE001
        print(f"[study] {kind} failed: {e!r}")
        return bot.reply(chat, f"⚠️ I couldn't finish that: {e}\nNothing was counted against your limit. Try again in a moment.")
    plans.consume(chat, "pdf")
    _deliver(bot, chat, path, f"{'📚 Your project is ready!' if kind == 'project' else '📓 Your revision notes are ready!'}\n{theme.SIGNATURE}")


def _deliver(bot, chat, path, caption, kind: str = "pdf"):
    try:
        send.file(chat, path, caption)
    except wa.WAError as e:
        return bot.reply(chat, "⚠️ I couldn't deliver the file: " + str(e)[:120])
    nudge = plans.upsell_text(store.user(chat), kind)
    if nudge:
        bot.wa.send_buttons(chat, nudge, [("fd:upgrade", "⬆️ Upgrade"), ("fd:plans", "⭐ Compare plans")])


def _run_mock(bot, m, s, paper, spec=None):
    chat = m.chat_id
    STATE.pop(chat, None)
    if not _guard(bot, chat, "mock"):
        return
    _busy(bot, chat, f"🎓 Building your {s['subject']} exam from past-paper questions… a few seconds.")
    try:
        q, ms, info = study.mock_exam_pdf(store.user(chat), s["board"], s["level"], s["subject"], paper, spec=spec)
    except Exception as e:  # noqa: BLE001
        print(f"[study] mock failed: {e!r}")
        return bot.reply(chat, f"⚠️ I couldn't finish that: {e}")
    plans.consume(chat, "mock")
    src = (f"{info['from_bank']} real past-paper questions" if info["from_bank"] else "no past-paper questions on this yet")
    note = f"{src}" + (f" + {info['generated']} written by Fundo AI" if info["generated"] else "")
    _deliver(bot, chat, q, f"🎓 Question paper · {info['n']} questions · {info['total']} marks\n_{note}_\n{theme.SIGNATURE}", "mock")
    _deliver(bot, chat, ms, "✅ Marking scheme (no peeking until you're done!)", "mock")


def _run_mockreq(bot, m, text):
    chat = m.chat_id
    STATE.pop(chat, None)
    u = store.user(chat)
    lvl = {"primary": "Primary", "alevel": "A-Level"}.get(u["level_type"], "O-Level")
    spec = bank.parse_request(text, {"level": lvl, "board": "ZIMSEC", "subject": ""})
    real = bank.match_subject(str(spec.get("subject", "")), spec["board"], spec["level"])
    if not real:
        subs = ", ".join(study.exam_subjects(spec["board"], spec["level"])[:25])
        _set(chat, "mockreq")
        return bot.reply(chat, f"🤔 I couldn't match that subject for {spec['board']} {spec['level']}. Try again with one of: {subs}")
    _run_mock(bot, m, {"board": spec["board"], "level": spec["level"], "subject": real}, None, spec=spec)


def _book_request(bot, chat, text):
    """Deterministic 'I want this book/paper': search the library, send the match or list matches, else log a request."""
    rows = library.smart_search(text, 10)
    if not rows:
        rid = store.add_request(chat, text)
        notify_owners(f"📚 Material request #{rid} from {chat}: {text[:200]}\nAdd it with /addurl or by uploading, then /fulfil {rid}")
        return bot.reply(chat, "🔎 I don't have that in the library yet. I've sent your request to the admin (ref #%d) and I'll message you as soon as it's added." % rid)
    if len(rows) == 1 or library.label(rows[0]) != library.label(rows[1]) and rows[0]["title"] != rows[1]["title"] and _strong(text, rows[0]) and not _strong(text, rows[1]):
        return _send_material(bot, chat, rows[0]["id"])
    _lib_list(bot, chat, rows, f"📚 I found matches for *{text[:40]}*")


def _strong(text: str, r: dict) -> bool:
    words = [w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2 and w not in library._STOP]
    hay = " ".join(str(r.get(k, "")) for k in ("title", "subject", "year", "level", "grade")).lower()
    return bool(words) and all(w in hay for w in words)


def _run_quiz(bot, chat, text):
    subject, topic = _split_subject(text)
    u = store.user(chat)
    if not _guard(bot, chat, "chat"):
        return
    _busy(bot, chat, "❓ Preparing your quiz…")
    try:
        qs = study.quiz_questions(subject, topic, u["grade"] or "Form 3", 5)
    except Exception as e:  # noqa: BLE001
        return bot.reply(chat, f"⚠️ {e}")
    plans.consume(chat, "chat")
    score = 0
    for i, q in enumerate(qs, 1):
        opts = [f"{'ABCD'[j]}" for j in range(4)]
        q = {**q, "question": plain(q["question"]), "options": [plain(o) for o in q["options"]], "explanation": plain(q["explanation"])}
        r = ask.ask(chat, f"Q{i}/{len(qs)}: {q['question']}"[:900], opts, timeout=300, details=[o[:70] for o in q["options"]])
        if r.get("answer") is None:
            return bot.reply(chat, "⏱ Quiz stopped (no answer). Send *menu* → Flash quiz to try again.")
        right = "ABCD"[q["answer"]]
        good = r["answer"] == right
        score += good
        bot.reply(chat, ("✅ Correct! " if good else f"❌ The answer is *{right}) {q['options'][q['answer']]}*. ") + q["explanation"])
    bot.reply(chat, f"🏁 You scored *{score}/{len(qs)}*. " + ("Excellent! 🔥" if score >= 4 else "Keep practising, you'll get there! 💪") + f"\n{theme.SIGNATURE}")


def _run_image(bot, chat, text):
    if not _guard(bot, chat, "image"):
        return
    _busy(bot, chat, "🎨 Drawing…")
    try:
        path = media.generate_image(text)
    except Exception as e:  # noqa: BLE001
        return bot.reply(chat, f"⚠️ {e}")
    plans.consume(chat, "image")
    _deliver(bot, chat, path, theme.SIGNATURE)


def _run_speak(bot, chat, text):
    if not _guard(bot, chat, "voice"):
        return
    try:
        path = media.speak(text)
    except Exception as e:  # noqa: BLE001
        return bot.reply(chat, f"⚠️ {e}")
    plans.consume(chat, "voice")
    try:
        send.file(chat, path, kind="audio")
    except wa.WAError as e:
        bot.reply(chat, "⚠️ I couldn't send the audio: " + str(e)[:100])


def _run_pay(bot, chat, text, plan):
    num = re.sub(r"\D", "", text)
    if not re.fullmatch(r"(263|0)?7[1-9]\d{7}", num):
        return bot.reply(chat, "That doesn't look like an EcoCash number. Send it like *0771234567*, or *cancel*.")
    num = "0" + num[-9:]
    ok, msg, pay = payments.start(chat, plan, num)
    if not ok:
        bot.reply(chat, "⚠️ " + msg + "\nNo problem, you can pay manually and send proof instead.")
        return action(bot, NS(chat_id=chat), f"manual:{plan}")
    STATE.pop(chat, None)
    bot.reply(chat, f"📲 Check your phone ({num}) and enter your EcoCash PIN to pay ${plans.PLANS[plan]['price']}. I'll confirm here as soon as it goes through.")
    payments.watch(pay["id"], chat, plan, pay["poll_url"], bot.deliver)


def _upload(bot, m, media_info) -> bool:
    chat = m.chat_id
    STATE.pop(chat, None)
    try:
        data, mime = bot.wa.download_media(media_info["id"], 25 * 1024 * 1024)
    except Exception as e:  # noqa: BLE001
        bot.reply(chat, f"⚠️ I couldn't download that file ({str(e)[:80]}).")
        return True
    name = media_info.get("filename") or f"upload_{int(time.time())}{'.pdf' if 'pdf' in mime else '.jpg'}"
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / re.sub(r"[^\w.\- ]", "_", name)
        src.write_bytes(data)
        ai = ""
        try:
            if vision.supported(mime.split(";")[0]):
                ai = vision.analyze(src, 'Reply with ONLY JSON: {"category": "syllabus|paper|marking|textbook|notes", "board": "ZIMSEC|Cambridge", "level": str, '
                                         '"subject": str, "year": str, "paper": str, "title": str} describing this exam/study material.')
        except Exception as e:  # noqa: BLE001
            print(f"[library] metadata detection skipped: {e!r}")
        meta = library.guess_meta(name, media_info.get("caption") or "", ai)
        is_owner = plans.is_owner(chat)
        mid, msg = library.add_upload(chat, src, name, meta, owner_upload=is_owner)
    if mid is None:
        bot.reply(chat, msg)
        return True
    if is_owner:
        bot.reply(chat, f"✅ Added to the library (#{mid}): {meta['title']}")
        if meta["category"] == "paper":
            bank.index_in_background(mid)
    else:
        bot.reply(chat, "📥 Thanks! Your upload is waiting for approval. You'll get a reward after every 3 approved uploads.")
        for o in owners():
            bot.deliver(o, f"📥 New upload #{mid} from {m.name} ({chat}): {meta['title']} [{meta['category']}, {meta['board']}, {meta['subject']} {meta['year']}]\nReply */approve {mid}* or */reject {mid}*")
    return True


# ---- admin -----------------------------------------------------------------------------------------------------------
def admin(bot, m, cmd: str, arg: str) -> None:
    chat = m.chat_id
    args = arg.split()
    if cmd == "stats":
        us = store.users()
        by = {}
        for u in us:
            by[u["plan"]] = by.get(u["plan"], 0) + 1
        bot.reply(chat, f"📊 *Fundo stats*\nStudents: {len(us)}\nPlans: {by}\nLibrary: {store.count_materials()}\nPaid payments: {len(store.payments('paid'))}\nUnlimited-for-all: {plans.unlimited_for_all()}")
    elif cmd == "payments":
        rows = store.payments("proof")
        bot.reply(chat, "\n".join(f"#{p['id']} {p['phone']} {p['plan']} ${p['amount']}" for p in rows) or "No payment proofs waiting.")
    elif cmd in ("approvepay", "rejectpay"):
        p = store.payment(int(args[0])) if args and args[0].isdigit() else None
        if not p or p["status"] not in ("proof", "pending"):
            return bot.reply(chat, "No waiting payment with that id.")
        if cmd == "approvepay":
            store.set_payment(p["id"], "paid")
            u = plans.activate(p["phone"], p["plan"])
            bot.reply(chat, f"✅ #{p['id']} approved: {p['phone']} is on {p['plan']}.")
            bot.deliver(p["phone"], f"✅ *Payment confirmed!* You're on *{p['plan']}* until {plans.fmt_date(u['plan_expires_at'])}. 💳 +{plans.PLAN_CREDITS[p['plan']]:,} credits added. Thank you! 🔥")
        else:
            store.set_payment(p["id"], "rejected")
            why = " ".join(args[1:]) or "we couldn't see the payment"
            bot.reply(chat, f"❌ #{p['id']} rejected.")
            bot.deliver(p["phone"], f"❌ We couldn't confirm your payment ({why}). Send *upgrade* to try again, or *support* to talk to us.")
    elif cmd == "addurl":
        parts = [x.strip() for x in arg.split("|")]
        if len(parts) < 7:
            return bot.reply(chat, "Usage: /addurl category|board|level|subject|year|title|url\ncategory: syllabus, paper, marking, textbook, notes")
        meta = dict(zip(("category", "board", "level", "subject", "year", "title"), parts[:6]))
        mid = library.add_url(meta, parts[6])
        bot.reply(chat, f"✅ Added #{mid}." if mid else "Could not add (duplicate?).")
        if mid and meta["category"] == "paper":
            bank.index_in_background(mid)
    elif cmd == "importjson":
        try:
            rows = json.loads(arg)
            bot.reply(chat, f"✅ Imported {library.import_json(rows if isinstance(rows, list) else [rows])} files.")
        except ValueError:
            bot.reply(chat, "Usage: /importjson [{\"category\":\"paper\",\"board\":\"ZIMSEC\",\"level\":\"olevel\",\"subject\":\"Maths\",\"year\":\"2022\",\"title\":\"...\",\"url\":\"https://...\"}]")
    elif cmd == "importmongo":
        if not mongo.enabled():
            return bot.reply(chat, "Set MONGODB_URI first.")
        bot.reply(chat, f"✅ Imported {mongo.pull()} records from MongoDB (students, library, questions). Existing rows were kept.")
    elif cmd == "syncmongo":
        bot.reply(chat, f"☁️ Queued {mongo.push_all()} records to MongoDB." if mongo.enabled() else "Set MONGODB_URI first.")
    elif cmd == "index":
        if args and args[0].isdigit():
            bot.reply(chat, f"🧠 Indexed {bank.index_material(int(args[0]))} questions.")
        else:
            bot.reply(chat, "🧠 Indexing all papers in the background…")
            threading.Thread(target=lambda: bank._safe(bank.index_all), daemon=True).start()
    elif cmd == "bank":
        bot.reply(chat, f"🧠 Question bank: {store.count_questions()} questions · library {store.count_materials()}")
    elif cmd == "requests":
        rows = store.requests()
        bot.reply(chat, "\n".join(f"#{r['id']} {r['phone']}: {r['text']}" for r in rows) or "No open requests.")
    elif cmd == "fulfil":
        r = store.close_request(int(args[0])) if args and args[0].isdigit() else None
        if r:
            bot.reply(chat, f"✅ #{r['id']} closed.")
            bot.deliver(r["phone"], f"📚 Good news! What you asked for ({r['text'][:80]}) is now in the library. Just ask me for it again and I'll send it.")
    elif cmd == "users":
        bot.reply(chat, "\n".join(f"{u['phone']} · {u['name'] or '-'} · {u['plan']} · {u['grade'] or '-'}" for u in store.users(30)) or "No students yet.")
    elif cmd == "broadcast":
        if not arg:
            return bot.reply(chat, "Usage: /broadcast <message>")
        n = 0
        for u in store.users():
            if u["welcomed"] and not u["blocked"]:
                bot.deliver(u["phone"], f"📢 {arg}\n{theme.SIGNATURE}")
                n += 1
        bot.reply(chat, f"📢 Sent to {n} students (those outside WhatsApp's 24h window get it when they next write).")
    elif cmd == "grant":
        if len(args) < 2 or args[1].upper() not in plans.PLANS:
            return bot.reply(chat, "Usage: /grant <number> <PLAN> [days]")
        u = plans.activate(norm_id(args[0]), args[1], int(args[2]) if len(args) > 2 and args[2].isdigit() else 30)
        bot.reply(chat, f"✅ {args[0]} is now {u['plan']} until {plans.fmt_date(u['plan_expires_at'])}.")
        bot.deliver(norm_id(args[0]), f"🎁 You have been upgraded to *{u['plan']}*! Send *usage* to see your limits.")
    elif cmd == "gift":
        if not args or args[0].upper() not in plans.PLANS:
            return bot.reply(chat, "Usage: /gift <PLAN> [uses]")
        code = store.make_gift(args[0].upper(), int(args[1]) if len(args) > 1 and args[1].isdigit() else 1)
        bot.reply(chat, f"🎁 Gift code for {args[0].upper()}: *{code}*\nStudents redeem it with: redeem {code}")
    elif cmd in ("block", "unblock"):
        if not args:
            return bot.reply(chat, f"Usage: /{cmd} <number>")
        store.update(norm_id(args[0]), blocked=1 if cmd == "block" else 0)
        bot.reply(chat, f"✅ {args[0]} {'blocked' if cmd == 'block' else 'unblocked'}.")
    elif cmd == "unlimited":
        on = (args[:1] or [""])[0].lower() in ("on", "1", "yes")
        store.set_flag("unlimited_all", on)
        bot.reply(chat, f"♾️ Unlimited for everyone: {'ON' if on else 'OFF'}")
    elif cmd == "pending":
        rows = store.materials("pending", limit=20)
        bot.reply(chat, "\n".join(f"#{r['id']} {r['title']} [{r['category']} {r['subject']} {r['year']}] from {r['uploader']}" for r in rows) or "Nothing waiting for approval.")
    elif cmd in ("approve", "reject"):
        if not (args and args[0].isdigit()):
            return bot.reply(chat, f"Usage: /{cmd} <id>")
        mat = library.approve(int(args[0])) if cmd == "approve" else library.reject(int(args[0]))
        if not mat:
            return bot.reply(chat, "No such upload.")
        bot.reply(chat, f"✅ #{args[0]} {cmd}d.")
        if cmd == "approve" and mat["category"] == "paper":
            bank.index_in_background(mat["id"])
        if cmd == "approve":
            note = plans.reward_upload(mat["uploader"])
            bot.deliver(mat["uploader"], f"✅ Your upload *{mat['title']}* was approved and is now in the library. Thank you!" + (f"\n{note}" if note else ""))
        else:
            bot.deliver(mat["uploader"], f"Your upload *{mat['title']}* wasn't accepted this time (unclear, duplicate or not exam material).")


# ---- entry -----------------------------------------------------------------------------------------------------------
def handle(bot, m, text: str) -> bool:
    """True if Fundo consumed this text message."""
    chat = m.chat_id
    low = text.strip().lower()
    if m.type != "text" and not text:
        return False
    u = store.user(chat)
    if u["blocked"] and not plans.is_owner(chat):
        return True
    cmd, _, arg = (text[1:] if text.startswith("/") else text).partition(" ")
    cmd = cmd.lower()
    act = arg.strip() if cmd == "fd" and text.startswith("/") else ""
    if cmd in OWNER_CMDS and text.startswith("/") and plans.is_owner(chat):
        admin(bot, m, cmd, arg.strip())
        return True
    if not u["welcomed"] and not onboarding_on():
        store.update(chat, welcomed=1)
        store.new_referral_code(chat)
        u["welcomed"] = 1
    if not u["welcomed"] and act not in ("accept", "about"):
        welcome(bot, m, text)
        return True
    if act:
        if onboarding(bot, chat, text, act):
            return True
        return action(bot, m, act)
    st0 = _state(chat)
    if low.isdigit() and st0 and st0["step"] == "menu" and 1 <= int(low) <= len(NUM_MENU):
        return action(bot, m, NUM_MENU[int(low) - 1][2])
    if st0 and st0["step"] == "libpick" and not text.startswith("/"):
        if re.fullmatch(r"[\d\s,.&and]+", low) and re.search(r"\d", low):
            return _pick_numbers(bot, chat, text, st0)
        STATE.pop(chat, None)                                       # anything else is a new request: fall through
        st0 = None
    if len(text) < 140 and not text.startswith("/") and not (st0 and st0["step"] not in ("menu",)):
        if MOCK_RX.search(low) and GEN_RX.search(low):
            if _guard(bot, chat, "mock"):
                _run_mockreq(bot, m, text)
            return True
        if BOOK_RX.search(low) and VERB_RX.search(low) and not GEN_RX.search(low.replace("get", "").replace("give", "")):
            _book_request(bot, chat, text)
            return True
    if low in ("cancel", "/cancel"):
        STATE.pop(chat, None)
        bot.reply(chat, "👌 Cancelled.")
        return True
    word = low.lstrip("/")
    if word in ("weblink", "webcode", "website"):                      # one-time code that lets this number sign up / reset on the website
        import secrets
        code = "".join(secrets.choice("0123456789") for _ in range(6))
        store.set_flag(f"webcode:{chat}", {"code": code, "exp": time.time() + 900})
        bot.reply(chat, f"🌐 Your website code is *{code}* (valid 15 minutes). Enter it on {theme.SITE} with this number to open your account there. Never share it.")
        return True
    if word in ("plans", "usage", "invite", "upgrade", "about", "account", "profile", "menu") and len(low) < 12:
        return action(bot, m, word)
    if cmd in ("redeem", "support", "speak") and arg.strip():
        a = arg.strip()
        if cmd == "redeem":
            plan, msg = store.redeem_gift(a, chat)
            if plan:
                x = plans.activate(chat, plan)
                bot.reply(chat, f"🎉 Gift code accepted! You are now on *{plan}* until {plans.fmt_date(x['plan_expires_at'])}.")
            else:
                bot.reply(chat, "❌ " + msg)
        elif cmd == "support":
            rid = store.add_report(chat, a)
            bot.reply(chat, f"✅ Message sent to support (ref #{rid}). We'll reply here.")
            for o in owners():
                bot.deliver(o, f"🆘 Support #{rid} from {m.name} ({chat}): {a[:500]}")
        else:
            _run_speak(bot, chat, a)
        return True
    s = _state(chat)
    if s and not text.startswith("/"):
        step = s["step"]
        if step in ("name", "school", "school_pick", "grade"):
            return onboarding(bot, chat, text, "")
        STATE.pop(chat, None)
        if step == "image":
            _run_image(bot, chat, text)
        elif step in ("project", "notebook"):
            _run_project(bot, chat, text, step)
        elif step == "quiz":
            _run_quiz(bot, chat, text)
        elif step == "speak":
            _run_speak(bot, chat, text)
        elif step == "pay":
            _set(chat, "pay", plan=s["plan"])
            _run_pay(bot, chat, text, s["plan"])
        elif step in ("libsearch", "libbrowse"):
            rows = [r for r in library.smart_search(text, 80) if not s.get("cat") or r["category"] == s["cat"]][:60]
            _set(chat, "libbrowse", **{k: v for k, v in s.items() if k not in ("step", "ts")})
            if rows:
                _lib_list(bot, chat, rows)
            else:
                _book_request(bot, chat, text)
        elif step == "mockreq":
            _run_mockreq(bot, m, text)
        elif step == "proof":
            _set(chat, "proof", plan=s["plan"])
            bot.reply(chat, "📸 Please send the payment *screenshot* (photo or PDF). Send *cancel* to stop.")
        elif step == "menu":
            return False
        else:
            return False
        return True
    return False


def handle_media(bot, m) -> bool:
    """Photos/documents sent while a file upload is expected. True if consumed."""
    s = _state(m.chat_id)
    if s and s["step"] == "upload" and m.media and m.media.get("kind") in ("document", "image"):
        return _upload(bot, m, m.media)
    if s and s["step"] == "proof" and m.media and m.media.get("kind") in ("document", "image"):
        return _proof(bot, m, s["plan"])
    cap = (m.text or "").lower()
    if m.media and m.media.get("kind") == "image" and re.search(r"\b(paid|payment|proof|ecocash|receipt)\b", cap):
        bot.reply(m.chat_id, "📸 Thanks! To activate your plan, send *upgrade*, choose the plan, then send the screenshot again.")
        return True
    return False


def _proof(bot, m, plan) -> bool:
    chat = m.chat_id
    STATE.pop(chat, None)
    try:
        data, mime = bot.wa.download_media(m.media["id"], 10 * 1024 * 1024)
    except Exception as e:  # noqa: BLE001
        bot.reply(chat, f"⚠️ I couldn't download the screenshot ({str(e)[:60]}). Please send it again.")
        _set(chat, "proof", plan=plan)
        return True
    d = DATA_DIR / "proofs"
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"proof_{chat}_{int(time.time())}{'.pdf' if 'pdf' in mime else '.png' if 'png' in mime else '.jpg'}"
    f.write_bytes(data)
    pid = store.add_payment(chat, f"MANUAL-{chat}-{int(time.time())}", plan, plans.PLANS[plan]["price"], "manual", "", status="proof", proof_file=f.name, note=(m.text or "")[:200])
    u = store.user(chat)
    for o in owners():
        try:
            send.file(o, f, f"💳 Payment proof #{pid}: {u['name'] or m.name} ({chat}) wants *{plan}* (${plans.PLANS[plan]['price']}).\n/approvepay {pid}   or   /rejectpay {pid} <reason>")
        except Exception as e:  # noqa: BLE001
            bot.deliver(o, f"💳 Payment proof #{pid} from {chat} for {plan} (could not forward the image: {str(e)[:60]}). /approvepay {pid}")
    bot.reply(chat, f"✅ Got it! Proof #{pid} is with the admin. You'll get a message here as soon as your *{plan}* plan is active.")
    return True


def onboarding_on() -> bool:
    import os
    return os.getenv("FUNDO_ONBOARDING", "1") != "0"      # 0 = skip the welcome/terms gate (private deployments, tests)


def needs_welcome(chat) -> bool:
    return onboarding_on() and not store.user(chat)["welcomed"]
