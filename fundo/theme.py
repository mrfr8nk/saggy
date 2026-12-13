"""Fundo AI brand: names, colours, links. Everything user-visible that is 'branding' lives here."""
import os

NAME = os.getenv("BOT_NAME", "Fundo AI")
TAGLINE = "Learn • Innovate • Excel"
SIGNATURE = "— _Fundo AI 🤖🔥_"
SITE = os.getenv("FUNDO_SITE", "fundoai.synapex.co.zw")
CHANNEL_URL = os.getenv("FUNDO_CHANNEL_URL", "https://whatsapp.com/channel/0029VbCigmv96H4JhJDwsd0X")
CREATOR = "Darrell Mucheri"
PARTNER = "Crejinai Makanyisa"

# PDF / design palette (from the original Fundo AI PDFs)
NAVY = "#0d1b2a"
BLUE = "#1e3a5f"
GOLD = "#c9a84c"
SKY = "#8fb3d0"
INK = "#1a202c"
MUTED = "#64748b"
LINE = "#e2e8f0"

WELCOME = f"""🤖 *{NAME} — Your Smart Academic Companion* 🔥

✨ *I can help you with:*
🎓 AI mock exams for all subjects
📚 School-based projects (ZIMSEC) as ready PDFs
📓 AI Notebook: exam-board revision notes
📄 Past papers, marking schemes, syllabuses & textbooks
❓ Quizzes and exam practice
🧠 Step-by-step explanations (Maths, Sciences, anything)
🖼️ Image analysis, and image generation
📑 PDF & document summaries
🎧 Voice notes in, audio answers out
💻 Coding help and *app building* (Pro plans)
🌍 Primary, O Level, A Level and Cambridge

👨‍💻 *Created by:* {CREATOR}
🤝 *Co-owner:* {PARTNER}
🔗 {SITE}

━━━━━━━━━━━━━━━━━━━
📜 By tapping *Accept* you agree to use this app for educational purposes only."""

FOOTER_PDF = f"{NAME}  ·  {SITE}"
