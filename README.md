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