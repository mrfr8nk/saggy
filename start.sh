#!/usr/bin/env bash
cd /home/ubuntu/sagentic_v2
# stop any existing instance
if [ -f .bot.pid ]; then
  kill "$(cat .bot.pid)" 2>/dev/null
fi
pkill -f 'python3 bot.py' 2>/dev/null
sleep 2
# start detached
nohup python3 bot.py > bot.log 2>&1 &
echo $! > .bot.pid
sleep 5
if kill -0 "$(cat .bot.pid)" 2>/dev/null; then
  echo "ALIVE pid=$(cat .bot.pid)"
else
  echo "DEAD"
fi
echo "--- LOG TAIL ---"
tail -12 bot.log
