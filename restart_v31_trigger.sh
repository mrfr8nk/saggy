#!/usr/bin/env bash
set -u
cd /home/ubuntu/sagentic_v2
LOG=/home/ubuntu/sagentic_v2/workspace/chat_5060660223/v31_restart_result.txt
OLDPID=$(pgrep -f 'python3 bot.py' | tr '\n' ',')
# kill old bot; supervisor.sh (systemd, independent) will relaunch in ~8s
pkill -f 'python3 bot.py'
sleep 14
NEWPID=$(pgrep -f 'python3 bot.py')
{
  echo "TRIGGER $(date)"
  echo "old pid: ${OLDPID:-none}"
  echo "new pid: ${NEWPID:-NONE!}"
  if [ -n "${NEWPID:-}" ] && [ "$NEWPID" != "$OLDPID" ]; then
    echo "STATUS: RESTARTED (pid changed)"
  elif [ -n "${NEWPID:-}" ]; then
    echo "STATUS: running but pid unchanged (check)"
  else
    echo "STATUS: NO NEW PROCESS - FAILED"
  fi
  echo "--- bot.log tail ---"
  tail -8 bot.log
  echo "--- .env keys still present ---"
  grep -oE '^[A-Z_]+=' .env
} > "$LOG" 2>&1
# self-clean the one-shot cron
CRONLINES=$(grep -v 'restart_v31_trigger' crontab 2>/dev/null)
[ -n "$CRONLINES" ] && (echo "$CRONLINES" | crontab -) || crontab -r 2>/dev/null
exit 0
