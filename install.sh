#!/usr/bin/env bash
# Sagentic: one-command install / update for a Debian or Ubuntu VPS.
#
#   curl -fsSL https://raw.githubusercontent.com/mrfr8nk/saggy/main/install.sh | sudo bash
#
# Skip the questions by passing the secrets (they are written to /opt/saggy/.env, never to git):
#   curl -fsSL https://raw.githubusercontent.com/mrfr8nk/saggy/main/install.sh | sudo \
#     TELEGRAM_TOKEN=123:abc AGNES_API_KEYS=key1,key2 OWNER_IDS=5060660223 bash
#
# Run it again at any time to UPDATE (code is pulled, .env and all data are kept). Afterwards use the `saggy` command:
#   saggy status | logs | restart | stop | update | env
#
# What it does: installs system packages, clones the repo to /opt/saggy, makes a venv, creates an unprivileged `sandbox` user
# (the agent's shell commands run as that user, so they cannot read your keys), writes .env, installs a systemd service that
# restarts on crash/reboot, and starts the bot. If it finds the old install in /home/ubuntu/sagentic_v2 it imports your
# .env, memory and workspaces and stops the old process (two bots with one token fight each other).
set -euo pipefail

REPO="${SAGGY_REPO:-https://github.com/mrfr8nk/saggy.git}"
BRANCH="${SAGGY_BRANCH:-main}"
APP="${SAGGY_DIR:-/opt/saggy}"
DATA="${SAGGY_DATA:-/var/lib/saggy}"
OLD="${SAGGY_OLD:-/home/ubuntu/sagentic_v2}"
SERVICE="saggy"
PW_PATH="/opt/pw-browsers"

c_ok=$'\033[32m'; c_warn=$'\033[33m'; c_err=$'\033[31m'; c_dim=$'\033[2m'; c_off=$'\033[0m'
say()  { printf '%s==>%s %s\n' "$c_ok" "$c_off" "$*"; }
warn() { printf '%s!! %s%s\n' "$c_warn" "$*" "$c_off" >&2; }
die()  { printf '%sERROR: %s%s\n' "$c_err" "$*" "$c_off" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || die "run as root:  curl -fsSL https://raw.githubusercontent.com/mrfr8nk/saggy/main/install.sh | sudo bash"

SKIP_SYSTEM="${SAGGY_SKIP_SYSTEM:-0}"   # tests only: skip apt/venv/systemd

# ------------------------------------------------------------------------------------------------ helpers
ask() {  # ask VAR "Prompt" [secret]   -> uses $VAR if already set, else asks on the terminal, else leaves it empty
  local var="$1" prompt="$2" secret="${3:-}" val="${!1:-}"
  if [ -z "$val" ] && [ -r /dev/tty ] && [ -w /dev/tty ]; then
    if [ -n "$secret" ]; then read -r -s -p "$prompt: " val </dev/tty >/dev/tty || true; echo >/dev/tty
    else read -r -p "$prompt: " val </dev/tty >/dev/tty || true; fi
  fi
  printf -v "$var" '%s' "$val"
}

env_get() { grep -E "^$2=" "$1" 2>/dev/null | head -n1 | cut -d= -f2- | sed -e 's/^"//' -e 's/"$//' || true; }

env_set() {  # env_set FILE KEY VALUE   (replace or append; value is never echoed)
  local f="$1" k="$2" v="$3"
  touch "$f"
  grep -vE "^$k=" "$f" > "$f.tmp" || true
  printf '%s=%s\n' "$k" "$v" >> "$f.tmp"
  chmod 600 "$f.tmp"          # a fresh file would be world-readable: it holds your keys
  mv "$f.tmp" "$f"
}

# ------------------------------------------------------------------------------------------------ 1. system packages
if [ "$SKIP_SYSTEM" != "1" ]; then
  command -v apt-get >/dev/null 2>&1 || die "this installer needs apt (Debian/Ubuntu). On other systems use Docker: see README."
  say "Installing system packages (a minute or two)"
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -qq
  apt-get install -y -qq --no-install-recommends git curl ca-certificates python3 python3-venv python3-pip ffmpeg jq zip unzip \
      ripgrep poppler-utils qpdf imagemagick tesseract-ocr fonts-dejavu-core build-essential >/dev/null

  # Node >= 18 is needed for React/Vite projects the agent builds (Ubuntu's packaged node is often too old)
  nv="$(node -v 2>/dev/null | sed 's/^v//; s/\..*//' || true)"
  if [ -z "${nv:-}" ] || [ "${nv:-0}" -lt 18 ]; then
    say "Installing Node.js 20"
    curl -fsSL https://deb.nodesource.com/setup_20.x | bash - >/dev/null 2>&1 && apt-get install -y -qq nodejs >/dev/null \
      || warn "could not install Node 20; React/Vite builds will not work until you install Node >= 18"
  fi

  # cloudflared gives the agent public https preview links for the apps it builds
  if ! command -v cloudflared >/dev/null 2>&1; then
    say "Installing cloudflared (public preview links)"
    arch="$(dpkg --print-architecture)"
    curl -fsSL -o /tmp/cloudflared.deb "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-${arch}.deb" \
      && dpkg -i /tmp/cloudflared.deb >/dev/null && rm -f /tmp/cloudflared.deb \
      || warn "cloudflared not installed; preview(action=link) will be unavailable (screenshots still work)"
  fi
fi

# ------------------------------------------------------------------------------------------------ 2. code
if [ -d "$APP/.git" ]; then
  say "Updating $APP"
  git -C "$APP" fetch -q origin "$BRANCH"
  if ! git -C "$APP" merge -q --ff-only "origin/$BRANCH" 2>/dev/null; then
    warn "local edits in $APP are in the way; saving them with 'git stash' and updating"
    git -C "$APP" stash -q --include-untracked || true
    git -C "$APP" reset -q --hard "origin/$BRANCH"
  fi
elif [ -n "${SAGGY_LOCAL_SRC:-}" ]; then   # tests: copy from a local folder
  mkdir -p "$APP"; cp -a "$SAGGY_LOCAL_SRC/." "$APP/"
else
  say "Cloning $REPO"
  [ -e "$APP" ] && [ -n "$(ls -A "$APP" 2>/dev/null)" ] && die "$APP exists and is not a git checkout; move it away or set SAGGY_DIR"
  git clone -q --depth 1 --branch "$BRANCH" "$REPO" "$APP"
fi

# ------------------------------------------------------------------------------------------------ 3. sandbox user + data dir
if ! id sandbox >/dev/null 2>&1; then
  say "Creating the unprivileged 'sandbox' user"
  [ "$SKIP_SYSTEM" = "1" ] || useradd -m -s /bin/bash sandbox
fi
SB_UID="$(id -u sandbox 2>/dev/null || echo 1001)"
SB_GID="$(id -g sandbox 2>/dev/null || echo 1001)"
mkdir -p "$DATA/workspace" "$DATA/custom_tools"
chmod 711 "$DATA" "$DATA/workspace"        # sandbox may walk through, never list or read the bot's own files
chmod 755 "$DATA/custom_tools"

# ------------------------------------------------------------------------------------------------ 4. import the old install (once)
ENVF="$APP/.env"
if [ ! -f "$ENVF" ] && [ -f "$OLD/.env" ]; then
  say "Found your old install in $OLD: importing .env, memory, workspaces and custom tools"
  cp "$OLD/.env" "$ENVF"
  for f in agent_memory.db gemini_memory.db; do [ -f "$OLD/$f" ] && [ ! -f "$DATA/$f" ] && cp "$OLD/$f" "$DATA/$f"; done
  [ -d "$OLD/workspace" ] && cp -an "$OLD/workspace/." "$DATA/workspace/" 2>/dev/null || true
  [ -d "$OLD/custom_tools" ] && cp -an "$OLD/custom_tools/." "$DATA/custom_tools/" 2>/dev/null || true
  chown -R "$SB_UID:$SB_GID" "$DATA"/workspace/*/ 2>/dev/null || true   # the agent's shell (user sandbox) must own its workspaces
  [ -f "$OLD/access.json" ] && [ ! -f "$DATA/access.json" ] && cp "$OLD/access.json" "$DATA/access.json"
  # drop settings that belonged to the WhatsApp / Fundo mix-up
  sed -i -E '/^(WA_|AGENT_BUILDER_MIN_PLAN|PAYNOW_|PAY_|BOT_PHONE|MONGO|FUNDO_|ALLOWED_NUMBERS)/d' "$ENVF"
fi
# stop whatever runs the old bot (it would fight the new one over the Telegram token: error 409)
if [ "$SKIP_SYSTEM" != "1" ]; then
  for u in $(grep -ls "sagentic_v2\|/saggy" /etc/systemd/system/*.service 2>/dev/null | xargs -r -n1 basename | grep -v "^$SERVICE.service$" || true); do
    warn "stopping and disabling old service $u"; systemctl disable --now "$u" >/dev/null 2>&1 || true
  done
  pkill -f "supervisor.sh" 2>/dev/null || true
  pkill -f "$OLD/bot.py" 2>/dev/null || true
  pkill -f "python3 bot.py" 2>/dev/null || true
fi

# ------------------------------------------------------------------------------------------------ 5. .env
if [ ! -f "$ENVF" ]; then
  cp "$APP/.env.example" "$ENVF"
fi
chmod 600 "$ENVF"; chown root:root "$ENVF"

TOKEN_NOW="${TELEGRAM_TOKEN:-$(env_get "$ENVF" TELEGRAM_TOKEN)}"
if [ -z "$TOKEN_NOW" ]; then ask TELEGRAM_TOKEN "Telegram bot token (from @BotFather)" secret; TOKEN_NOW="${TELEGRAM_TOKEN:-}"; fi
KEYS_NOW="${AGNES_API_KEYS:-$(env_get "$ENVF" AGNES_API_KEYS)}"
if [ -z "$KEYS_NOW" ]; then ask AGNES_API_KEYS "Agnes API key(s), comma separated" secret; KEYS_NOW="${AGNES_API_KEYS:-}"; fi
OWN_NOW="${OWNER_IDS:-$(env_get "$ENVF" OWNER_IDS)}"
if [ -z "$OWN_NOW" ]; then ask OWNER_IDS "Your Telegram user id (send /id to @userinfobot; Enter to skip)"; OWN_NOW="${OWNER_IDS:-}"; fi

[ -n "$TOKEN_NOW" ] && env_set "$ENVF" TELEGRAM_TOKEN "$TOKEN_NOW"
[ -n "$KEYS_NOW" ] && env_set "$ENVF" AGNES_API_KEYS "$KEYS_NOW"
[ -n "$OWN_NOW" ] && env_set "$ENVF" OWNER_IDS "$OWN_NOW"
[ -n "${GEMINI_API_KEYS:-}" ] && env_set "$ENVF" GEMINI_API_KEYS "$GEMINI_API_KEYS"
[ -n "${BOT_NAME:-}" ] && env_set "$ENVF" BOT_NAME "$BOT_NAME"
# the unit file sets these too; keeping them in .env makes `python bot.py` by hand behave the same
env_set "$ENVF" DATA_DIR "$DATA"
env_set "$ENVF" SANDBOX_UID "$SB_UID"
env_set "$ENVF" SANDBOX_GID "$SB_GID"
env_set "$ENVF" PLAYWRIGHT_BROWSERS_PATH "$PW_PATH"

BOT_USER=""
if [ -n "$TOKEN_NOW" ] && command -v curl >/dev/null 2>&1; then
  BOT_USER="$(printf 'url = "https://api.telegram.org/bot%s/getMe"\n' "$TOKEN_NOW" | curl -fsS --max-time 10 -K - 2>/dev/null | jq -r '.result.username // empty' 2>/dev/null || true)"
  [ -z "$BOT_USER" ] && warn "Telegram did not accept that token (or is unreachable). Fix it with:  saggy env"
fi

chmod 600 "$ENVF"
[ "$SKIP_SYSTEM" = "1" ] && { say "SKIP_SYSTEM: stopping before venv/systemd"; exit 0; }

# ------------------------------------------------------------------------------------------------ 6. python env
say "Setting up Python packages"
[ -d "$APP/.venv" ] || python3 -m venv "$APP/.venv"
"$APP/.venv/bin/pip" install -q --upgrade pip
"$APP/.venv/bin/pip" install -q -r "$APP/requirements.txt"
if [ "${WITH_BROWSER:-1}" = "1" ]; then
  say "Installing headless Chromium for screenshots and the browser tool (about 400 MB, one time)"
  PLAYWRIGHT_BROWSERS_PATH="$PW_PATH" "$APP/.venv/bin/playwright" install --with-deps chromium >/dev/null 2>&1 \
    || warn "Chromium install failed; the browser/preview-screenshot tools will be unavailable. Retry: saggy browser"
  chmod -R a+rX "$PW_PATH" 2>/dev/null || true
fi
# the agent's shell commands (user `sandbox`) must be able to read the code, skills and the venv
chmod -R a+rX "$APP" 2>/dev/null || true
chmod 600 "$ENVF"
# nice-to-have libraries install in the background so the bot comes up right away
if [ -f "$APP/requirements-extra.txt" ]; then
  nohup "$APP/.venv/bin/pip" install -q -r "$APP/requirements-extra.txt" >/var/log/saggy-extras.log 2>&1 &
fi

# ------------------------------------------------------------------------------------------------ 7. service + helper command
cat > "/etc/systemd/system/$SERVICE.service" <<UNIT
[Unit]
Description=Sagentic Telegram agent
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=$APP
ExecStart=$APP/.venv/bin/python bot.py
Environment=PYTHONUNBUFFERED=1 DATA_DIR=$DATA SANDBOX_UID=$SB_UID SANDBOX_GID=$SB_GID PLAYWRIGHT_BROWSERS_PATH=$PW_PATH AUTO_SETUP_TOOLS=0
Restart=always
RestartSec=5
# stop = also stop the preview servers / browsers the agent started
KillMode=control-group
TimeoutStopSec=20
LimitNOFILE=65536

[Install]
WantedBy=multi-user.target
UNIT

cat > /usr/local/bin/saggy <<CMD
#!/usr/bin/env bash
# Control the Sagentic bot.   saggy status | logs | restart | stop | start | update | env | browser
case "\${1:-status}" in
  status)  systemctl status $SERVICE --no-pager -l | head -20 ;;
  logs)    journalctl -u $SERVICE -f -n 80 --no-pager ;;
  restart) systemctl restart $SERVICE && echo restarted ;;
  stop)    systemctl stop $SERVICE && echo stopped ;;
  start)   systemctl start $SERVICE && echo started ;;
  update)  exec bash $APP/install.sh ;;
  env)     \${EDITOR:-nano} $APP/.env && systemctl restart $SERVICE && echo "saved, restarted" ;;
  browser) PLAYWRIGHT_BROWSERS_PATH=$PW_PATH $APP/.venv/bin/playwright install --with-deps chromium && chmod -R a+rX $PW_PATH ;;
  *) echo "usage: saggy status|logs|restart|stop|start|update|env|browser" ;;
esac
CMD
chmod +x /usr/local/bin/saggy

systemctl daemon-reload
systemctl enable "$SERVICE" >/dev/null 2>&1
if [ -z "$TOKEN_NOW" ] || [ -z "$KEYS_NOW" ]; then
  warn "TELEGRAM_TOKEN / AGNES_API_KEYS are not set yet. Run:  saggy env   (then it starts automatically)"
  exit 0
fi
systemctl restart "$SERVICE"

# ------------------------------------------------------------------------------------------------ 8. verify
say "Waiting for the bot to come up"
ok=0
for _ in $(seq 1 20); do
  sleep 1
  if ! systemctl is-active --quiet "$SERVICE"; then break; fi
  if journalctl -u "$SERVICE" --since "-30s" --no-pager 2>/dev/null | grep -qi "bot started\|BOT INITIALISED"; then ok=1; break; fi
done
if [ "$ok" = "1" ] || systemctl is-active --quiet "$SERVICE"; then
  echo
  say "Sagentic is running${BOT_USER:+ as @$BOT_USER}."
  [ -z "$OWN_NOW" ] && warn "No owner set: message the bot, send /id, then run:  saggy env  and add OWNER_IDS=<your id>"
  printf '%s   saggy logs     live log\n   saggy restart  restart\n   saggy update   pull the latest code (keeps your data)\n   saggy env      edit keys%s\n' "$c_dim" "$c_off"
else
  warn "The service did not stay up. Last log lines:"
  journalctl -u "$SERVICE" -n 25 --no-pager || true
  exit 1
fi
