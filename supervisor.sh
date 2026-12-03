#!/usr/bin/env bash
# Self-healing supervisor for the Sagentic bot.
# Restarts bot.py whenever it exits (e.g. Telegram 409 clears later).
cd /home/ubuntu/sagentic_v2

# one supervisor at a time
if [ -f .sup.pid ] && kill -0 "$(cat .sup.pid)" 2>/dev/null; then
  echo "supervisor already running pid=$(cat .sup.pid)"
  exit 0
fi
echo $$ > .sup.pid

echo "[$(date)] supervisor started" >> bot.log
while true; do
  pkill -f 'python3 bot.py' 2>/dev/null
  sleep 1
  nohup python3 bot.py >> bot.log 2>&1 &
  BOTPID=$!
  wait "$BOTPID"
  rc=$?
  echo "[$(date)] bot exited rc=$rc, restarting in 8s" >> bot.log
  sleep 8
done
