#!/usr/bin/env bash
# Sagentic bot start/stop for the VPS (no systemd, no sudo needed)
set -e
cd /home/ubuntu/sagentic_v2

if [ "${1:-}" = "stop" ]; then
  if [ -f .bot.pid ]; then
    kill "$(cat .bot.pid)" 2>/dev/null || true
    rm -f .bot.pid
    echo "stopped"
  else
    echo "no .bot.pid found"
  fi
  exit 0
fi

# start
nohup python3 bot.py > /home/ubuntu/sagentic_v2/bot.log 2>&1 &
echo $! > /home/ubuntu/sagentic_v2/.bot.pid
echo "started, pid $(cat .bot.pid)"
