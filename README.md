# Jarvis

A terminal assistant for tasks and ideas, built as a part of a personal challenge to learn everything from git to ai Agents.

## Features
- Tasks with due dates and a daily briefing with overdue reminders
- Save, search and delete ideas
- Finished tasks are removed at startup after 24 hours
- Backups, /undo, and fallback between AI providers

## Setup (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Set at least one of these environment variables: `OPENROUTER_API_KEY` or `GROQ_API_KEY`.
Never put a key in the code or in this file. Reopen the terminal after setting one.

## Run

```powershell
python jarvisV1.py
```

## Test

```powershell
python -m pytest -q
```

## Privacy
Your messages, tasks and ideas can be sent to the AI provider.

## Known limits
- `/undo` reverses only the last save
- Restore tries only the newest backup
- Slow requests show nothing while waiting
- Some tests (atomic save, backup retention, double undo) are weak