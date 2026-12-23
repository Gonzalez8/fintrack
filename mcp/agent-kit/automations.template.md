# Automations

<!--
Notices the agent sends you without being asked. The agent manages them itself when you ask ("let me know on
Mondays and Tuesdays at 8 how the portfolio is doing", "pause the summary", "only on Mondays"); notices.py, run by
cron, runs the ones that are due with a read-only token. Task names and texts can be in your own language.

One task per "## Name" section, with these lines:
  - When: days and time. Examples: "mon, tue 08:00" · "weekdays 07:30" · "every day 20:00" · "weekends 10:00" ·
    "day 1 09:00" (every month) · several times: "weekdays 08:00 and 20:00". Spanish works too: "lunes y martes,
    08:00" · "laborables 07:30" · "fines de semana 10:00" · "día 1 09:00"
  - Do: what it has to look at and tell you
  - Quiet when: when it is not worth writing to you (then no message arrives)
  - Status: active | paused

Check the file with: python3 notices.py --list
Try a task without delivering it: python3 notices.py --now "Name" --dry-run
-->

## Morning summary
- When: mon, tue 08:00
- Do: summary of how my portfolio is doing and relevant news about what I hold
- Quiet when: no position has moved more than 3 % since the last summary and there is no relevant news
- Status: paused
