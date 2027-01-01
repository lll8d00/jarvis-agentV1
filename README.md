# Jarvis

A terminal assistant for tasks and ideas, built as part of a personal 15-day challenge to learn Git, GitHub, Python and AI agents from scratch.

## Features
- Tasks with due dates and a daily briefing with overdue reminders
- Save, search and delete ideas
- Finished tasks are removed at startup after 24 hours
- Backups, `/undo`, and automatic fallback between AI providers
- 47 automated tests

## Commands
- `/help` — show help (instant, offline, no API call)
- `/undo` — restore the most recent backup (undoes your last change)
- `/today` — show today's briefing instantly (no API call)
- `/ideas` — list all saved ideas instantly (no API call)
- `quit` or `exit` — leave the app (Ctrl+C also exits cleanly)

## Example prompts
- `add a task: buy bread, due friday`
- `what do I have today?`
- `mark task 2 as done`
- `move task 3 to tomorrow`
- `delete task 5`
- `idea: a photo series on night markets`
- `what ideas did I have about photos?`

Dates you can say: `today`, `tomorrow`, `yesterday`, `friday`, `this friday`, `next friday`, or `YYYY-MM-DD`.

## Setup (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Set at least one of these environment variables: `OPENROUTER_API_KEY` or `GROQ_API_KEY`.
Never put a key in the code or in this file.

In PowerShell (the key is hidden while you paste):

```powershell
$sec = Read-Host "Paste your API key (hidden) and press Enter" -AsSecureString
$plain = [System.Net.NetworkCredential]::new("", $sec).Password
[Environment]::SetEnvironmentVariable("OPENROUTER_API_KEY", $plain, "User")
```

Use `GROQ_API_KEY` instead of `OPENROUTER_API_KEY` for Groq.

Reopen the terminal after setting one (a new terminal reads the saved value).

## Reminders (Windows Task Scheduler)

`reminder.py` shows a Windows popup with the daily briefing when something is due or overdue:

```powershell
python reminder.py
```

To run it automatically every day at 08:00, create the Task Scheduler task once:

```powershell
$action = New-ScheduledTaskAction -Execute "C:\Users\abdor\dev\ai-journey\day14\.venv\Scripts\pythonw.exe" -Argument "C:\Users\abdor\dev\ai-journey\day14\reminder.py" -WorkingDirectory "C:\Users\abdor\dev\ai-journey\day14"
$trigger = New-ScheduledTaskTrigger -Daily -At "08:00"
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable
Register-ScheduledTask -TaskName "JarvisReminder" -Action $action -Trigger $trigger -Settings $settings -Force
```

The popup appears only while the PC is on and you are logged in.
Already-reminded tasks are skipped for the rest of the day (state is stored in `reminder_state.json`, which is gitignored).
Notifications appear as Windows toasts via `winotify`; if a toast fails, Jarvis falls back to a popup dialog.

## Background runner

`runner.py` runs quietly at logon (Task Scheduler task `JarvisRunner`) and writes `runner_status.json` (heartbeat every 60s). Start/stop: `Start-ScheduledTask -TaskName "JarvisRunner"` / `Stop-ScheduledTask -TaskName "JarvisRunner"`.

## Background runner

`runner.py` writes a heartbeat to `runner_status.json` every 60s (gitignored). It starts at logon via the Windows Run key (`HKCU\Software\Microsoft\Windows\CurrentVersion\Run`, name `JarvisRunner`), since Task Scheduler registration is denied for this user.

Start manually: `Start-Process "...\day14\.venv\Scripts\pythonw.exe" -ArgumentList "...\day14\runner.py" -WorkingDirectory "...\day14"`
Stop: `Get-Process pythonw -ErrorAction SilentlyContinue | Stop-Process`

## Phone capture (ntfy)

`ntfy_listener.py` polls a private ntfy topic and adds each message as an idea.

Setup once: create an unguessable topic (letters, digits, dashes) and store it in the `NTFY_TOPIC` environment variable (never in code):

```powershell
$sec = Read-Host "Paste your NTFY_TOPIC (hidden), then Enter" -AsSecureString
$plain = [System.Net.NetworkCredential]::new("", $sec).Password
[Environment]::SetEnvironmentVariable("NTFY_TOPIC", $plain, "User")
```

On the phone: install the **ntfy** app and subscribe to the same topic.

Run the listener: `python ntfy_listener.py` (Ctrl+C stops it). Messages sent from the phone to that topic become ideas in Jarvis.

## Web search

`search_web(query)` uses the free DuckDuckGo Instant Answer API (no API key). The model can call it for facts outside your own tasks/ideas. Results may be empty for many queries — DuckDuckGo's instant-answer API only returns summaries for well-known topics.

## Web GUI (Streamlit)

A local read-only dashboard: `streamlit run streamlit_app.py` → open http://localhost:8501. Shows task/done/idea counts, today's briefing, and the full task list. Requires `streamlit` (in requirements.txt). Stops with Ctrl+C in the terminal.

## Architecture (full)

- `config.py` — constants, providers, paths
- `dates.py` — natural-language date parsing
- `storage.py` — JSON storage, atomic saves, dated backups, cleanup, undo, corruption check
- `tools.py` — tools (tasks, ideas, briefing, web search), schemas, whitelist dispatcher
- `logsetup.py` — file logging to `jarvis.log`
- `jarvisV1.py` — system prompt, provider fallback/retries, history trim, main loop, `chat_turn`
- `reminder.py`, `reminder_state.py` — popup reminder with once-per-day dedupe
- `notifier.py` — `winotify` toast with popup fallback
- `runner.py` — background heartbeat at logon (Run key)
- `ntfy_listener.py` — phone capture (ntfy topic poll, dedupe)
- `streamlit_app.py` — local web GUI (dashboard, tasks, ideas, chat)
- `agent.py` — Day 14 V0 plain-text agent (kept for history)
- `test_jarvisV1.py` — 82 tests, 70% coverage

## Background processes (start once per session)

- Streamlit GUI: `streamlit run streamlit_app.py --server.port 8501` (leave running; browser at http://localhost:8501)
- ntfy listener: `python ntfy_listener.py` (Ctrl+C to stop)
- Runner: auto-starts at logon (Run key); `Start-Process ...\pythonw.exe -ArgumentList ...\runner.py` for manual