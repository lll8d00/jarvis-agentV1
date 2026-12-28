import json
import os
import shutil
import time
from datetime import date, datetime, timedelta

import requests

PROVIDERS = [
    {
        "name": "openrouter",
        "url": "https://openrouter.ai/api/v1/chat/completions",
        "key_env": "OPENROUTER_API_KEY",
                "models": [
            "google/gemma-4-26b-a4b-it:free",
            "recursive/flint-v1.1:free",
            "nvidia/nemotron-3.5-lightning:free",
        ],
    },
    {
        "name": "groq",
        "url": "https://api.groq.com/openai/v1/chat/completions",
        "key_env": "GROQ_API_KEY",
        "models": [
            "openai/gpt-oss-120b",
            "openai/gpt-oss-20b",
        ],
    },
]
MAX_STEPS = 10
MAX_HISTORY = 14
MAX_TOOL_RESULT_CHARS = 1500
MAX_RETRIES = 2
SHOW_USAGE = False
DEBUG = False

# Keep the data next to this script, whatever folder you run it from
FOLDER = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(FOLDER, "jarvis_data.json")
BACKUP_FILE = DATA_FILE + ".bak"


BACKUP_DIR = os.path.join(FOLDER, "backups")
BACKUP_KEEP = 7
# ---------- storage ----------

def load_data():
    if not os.path.exists(DATA_FILE):
        return {"next_id": 1, "tasks": [], "ideas": []}
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def cleanup_old_tasks():
    data = load_data()
    limit = datetime.now() - timedelta(hours=24)
    kept = [t for t in data["tasks"]
            if not t["done_at"] or datetime.fromisoformat(t["done_at"]) > limit]
    removed = len(data["tasks"]) - len(kept)
    if removed:
        data["tasks"] = kept
        save_data(data)
    return removed


def make_dated_backup():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    target = os.path.join(BACKUP_DIR, f"jarvis_data_{stamp}.json")
    shutil.copy(DATA_FILE, target)
    files = sorted(os.listdir(BACKUP_DIR))
    for old in files[:-BACKUP_KEEP]:
        os.remove(os.path.join(BACKUP_DIR, old))

def save_data(data):
    if os.path.exists(DATA_FILE):
        make_dated_backup()
        shutil.copy(DATA_FILE, BACKUP_FILE)
    temp_file = DATA_FILE + ".tmp"
    with open(temp_file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(temp_file, DATA_FILE)


def new_id(data):
    number = data["next_id"]
    data["next_id"] += 1
    return number


def find_task(data, task_id):
    for task in data["tasks"]:
        if task["id"] == int(task_id):
            return task
    return None


def show(task):
    mark = "done" if task["done_at"] else "not done"
    return f'#{task["id"]} {task["text"]} (due {task["due"]}, {mark})'

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def parse_date(text):
    if not text:
        return date.today().isoformat()
    text = text.strip().lower()
    today = date.today()
    if text in ("today", "todays", "today's"):
        return today.isoformat()
    if text == "tomorrow":
        return (today + timedelta(days=1)).isoformat()
    if text == "yesterday":
        return (today - timedelta(days=1)).isoformat()
    add_week = False
    if text.startswith("next "):
        add_week = True
        text = text[5:].strip()
    elif text.startswith("this "):
        text = text[5:].strip()
    if text in WEEKDAYS:
        target = WEEKDAYS.index(text)
        days_ahead = (target - today.weekday()) % 7
        if days_ahead == 0:
            days_ahead = 7
        if add_week:
            days_ahead += 7
        return (today + timedelta(days=days_ahead)).isoformat()
    return date.fromisoformat(text).isoformat()


# ---------- tools ----------

def add_task(text, due=None):
    if not text.strip():
        return "Error: task text is empty."
    due = parse_date(due)
    data = load_data()
    task = {"id": new_id(data), "text": text.strip(), "due": due, "done_at": None}
    data["tasks"].append(task)
    save_data(data)
    return "Added " + show(task)


def list_tasks(only_undone=False, day=None):
    tasks = load_data()["tasks"]
    if only_undone is True or (isinstance(only_undone, str) and only_undone.lower() == "true"):
        tasks = [t for t in tasks if not t["done_at"]]
    if day:
        day = parse_date(day)
        tasks = [t for t in tasks if t["due"] == day]
    tasks = sorted(tasks, key=lambda t: t["due"])
    return "\n".join(show(t) for t in tasks) or "No matching tasks."


def mark_done(task_id):
    data = load_data()
    task = find_task(data, task_id)
    if not task:
        return f"Error: there is no task #{task_id}."
    if task["done_at"]:
        return "That task is already done."
    task["done_at"] = datetime.now().isoformat()
    save_data(data)
    return "Marked done: " + task["text"]


def reschedule_task(task_id, due):
    data = load_data()
    task = find_task(data, task_id)
    if not task:
        return f"Error: there is no task #{task_id}."
    task["due"] = parse_date(due)
    save_data(data)
    return "Moved " + show(task)


def delete_task(task_id):
    data = load_data()
    task = find_task(data, task_id)
    if not task:
        return f"Error: there is no task #{task_id}."
    try:
        answer = input(f'Delete "{task["text"]}"? type y or n: ').strip().lower()
    except (KeyboardInterrupt, EOFError):
        return "Deletion cancelled by user."
    if answer != "y":
        return "Deletion cancelled by user."
    data["tasks"].remove(task)
    save_data(data)
    return "Deleted."


def daily_briefing():
    # Python does the date math, so the model cannot get it wrong
    today = date.today()
    groups = {"OVERDUE MORE THAN 3 DAYS": [], "OVERDUE 2-3 DAYS": [],
              "NOT DONE YESTERDAY": [], "TODAY": []}
    for t in load_data()["tasks"]:
        if t["done_at"]:
            continue
        late = (today - date.fromisoformat(t["due"])).days
        if late == 0:
            groups["TODAY"].append(t)
        elif late < 0:
            continue
        elif late == 1:
            groups["NOT DONE YESTERDAY"].append(t)
        elif late <= 3:
            groups["OVERDUE 2-3 DAYS"].append(t)
        else:
            groups["OVERDUE MORE THAN 3 DAYS"].append(t)
    lines = []
    for title, tasks in groups.items():
        if tasks:
            lines.append(title + ":")
            lines += ["  " + show(t) for t in tasks]
    return "\n".join(lines) or "You're all caught up. Nothing left for today."


def add_idea(text):
    if not text.strip():
        return "Error: idea is empty."
    data = load_data()
    data["ideas"].append({"id": new_id(data), "text": text.strip(),
                          "created": date.today().isoformat()})
    save_data(data)
    return "Idea saved."


def search_ideas(keyword=""):
    found = [i for i in load_data()["ideas"]
             if keyword.lower() in i["text"].lower()]
    return "\n".join(f'#{i["id"]} [{i["created"]}] {i["text"]}'
                     for i in found) or "No ideas found."

def delete_idea(idea_id):
    data = load_data()
    idea = None
    for item in data["ideas"]:
        if item["id"] == int(idea_id):
            idea = item
            break
    if not idea:
        return f"Error: there is no idea #{idea_id}."
    try:
        answer = input(f'Delete idea "{idea["text"]}"? type y or n: ').strip().lower()
    except (KeyboardInterrupt, EOFError):
        return "Deletion cancelled by user."
    if answer != "y":
        return "Deletion cancelled by user."
    data["ideas"].remove(idea)
    save_data(data)
    return "Idea deleted."

# ---------- tool descriptions for the model ----------

def tool(name, description, required=(), **params):
    return {"type": "function", "function": {
        "name": name,
        "description": description,
        "parameters": {"type": "object", "properties": params,
                       "required": list(required)}}}


TEXT = {"type": "string"}
DAY = {"type": "string", "description": "Date as YYYY-MM-DD, or a word like today, tomorrow, or friday"}
ID = {"type": "integer", "description": "The task's # number"}

TOOLS = [
    tool("add_task", "Add a task. Leave due empty for today.", ["text"], text=TEXT, due=DAY),
    tool("list_tasks", "List tasks. only_undone shows unfinished ones; day filters by date.",
         only_undone={"type": "boolean"}, day=DAY),
    tool("mark_done", "Mark a task done.", ["task_id"], task_id=ID),
    tool("reschedule_task", "Move a task to another date.", ["task_id", "due"], task_id=ID, due=DAY),
    tool("delete_task", "Delete a task. The user confirms in the terminal.", ["task_id"], task_id=ID),
    tool("daily_briefing", "Use when asked what to do today or what was missed."),
    tool("add_idea", "Save an idea, keeping the user's own words.", ["text"], text=TEXT),
    tool("search_ideas", "Find saved ideas. An empty keyword returns all of them.", keyword=TEXT),
    tool("delete_idea", "Delete a saved idea. The user confirms in the terminal.", ["idea_id"], idea_id=ID),
]

# Only functions in this dictionary can ever be run by the model
FUNCTIONS = {f.__name__: f for f in (
    add_task, list_tasks, mark_done, reschedule_task, delete_task,
    daily_briefing, add_idea, search_ideas, delete_idea)}


def run_tool(call):
    name = call["function"]["name"]
    if name not in FUNCTIONS:
        return "Error: unknown tool: " + name
    try:
        args = json.loads(call["function"].get("arguments") or "{}")
        return FUNCTIONS[name](**args)
    except Exception as error:
        return f"Error: {error}"


# ---------- agent ----------
def debug(*args):
    if DEBUG:
        print(*args)


def system_message():
    today = date.today()
    return {"role": "system", "content": (
        "You are Jarvis, a warm and concise personal assistant. "
        f"Today is {today.strftime('%A')} {today.isoformat()}. "
        "Always use the tools for tasks and ideas; never invent them. "
        "You can pass dates like 'today', 'tomorrow', 'friday', 'this friday', or 'next friday'; "
        "Python converts them (friday/this friday = the coming Friday, next friday = the Friday after). "
        "When showing tasks or ideas, list every item the tool returned. "
        "Mention tasks overdue more than 3 days first."
    )}


def trim_history(messages):
    kept = messages[-MAX_HISTORY:]
    # A history must not start with a tool result, so start at a user message
    while kept and kept[0]["role"] != "user":
        kept.pop(0)
    return kept


def call_model(messages):
    last_error = None
    for provider in PROVIDERS:
        key = os.environ.get(provider["key_env"])
        if not key:
            debug(f"[{provider['name']}] no API key ({provider['key_env']}) — skipping.")
            continue
        for model in provider["models"]:
            for attempt in range(1, MAX_RETRIES + 1):
                try:
                    response = requests.post(
                        provider["url"],
                        headers={"Authorization": "Bearer " + key,
                                 "Content-Type": "application/json"},
                        json={"model": model,
                              "messages": [system_message()] + messages,
                              "tools": TOOLS},
                        timeout=20,
                    )
                except requests.RequestException as error:
                    last_error = f"{provider['name']}/{model}: {error}"
                    if attempt == MAX_RETRIES:
                        debug(f"[{provider['name']}/{model}] network problem: {error} — trying next.")
                        break
                    wait = attempt * 2
                    debug(f"[{provider['name']}/{model}] network problem, retrying in {wait}s...")
                    time.sleep(wait)
                    continue

                if response.status_code == 429:
                    last_error = f"{provider['name']}/{model}: 429"
                    debug(f"[{provider['name']}/{model}] busy (429) — trying next model/provider.")
                    break

                if response.status_code >= 500:
                    last_error = f"{provider['name']}/{model}: {response.status_code}"
                    if attempt == MAX_RETRIES:
                        debug(f"[{provider['name']}/{model}] server error {response.status_code} — trying next.")
                        break
                    wait = attempt * 2
                    debug(f"[{provider['name']}/{model}] server error {response.status_code}, retrying in {wait}s...")
                    time.sleep(wait)
                    continue

                if response.status_code != 200:
                    last_error = f"{provider['name']}/{model}: {response.status_code}"
                    debug(f"[{provider['name']}/{model}] API error {response.status_code}: {response.text[:200]}")
                    break

                try:
                    body = response.json()
                except ValueError as error:
                    last_error = f"{provider['name']}/{model}: bad JSON"
                    debug(f"[{provider['name']}/{model}] bad JSON: {error} — trying next.")
                    break

                if SHOW_USAGE:
                    usage = body.get("usage") or {}
                    print(f"[usage/{provider['name']}] prompt:", usage.get("prompt_tokens", "?"),
                          "completion:", usage.get("completion_tokens", "?"),
                          "total:", usage.get("total_tokens", "?"),
                          "cost:", usage.get("cost", "?"))

                try:
                    return body["choices"][0]["message"]
                except (KeyError, IndexError, TypeError) as error:
                    last_error = f"{provider['name']}/{model}: bad response shape"
                    debug(f"[{provider['name']}/{model}] bad response shape: {error} — trying next.")
                    break

    print("All providers/models failed. Last error:", last_error)
    return None
HELP_TEXT = """
Jarvis commands
---------------
/help   show this help
/undo   restore the most recent backup (undoes your last change)

Just talk naturally, for example:
  add a task: buy bread, due friday
  what do I have today?
  mark task 2 as done
  move task 3 to tomorrow
  delete task 5
  idea: a photo series on night markets
  what ideas did I have about photos?

Dates you can say: today, tomorrow, yesterday, friday,
this friday, next friday, or YYYY-MM-DD.

Type quit (or press Ctrl+C) to exit.
"""
def undo_last_change():
    if not os.path.isdir(BACKUP_DIR):
        return "No backups available to undo."
    files = sorted(f for f in os.listdir(BACKUP_DIR) if f.endswith(".json"))
    if not files:
        return "No backups available to undo."
    latest = os.path.join(BACKUP_DIR, files[-1])
    try:
        with open(latest, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as error:
        return f"Error: could not read backup ({error})."
    temp_file = DATA_FILE + ".tmp"
    with open(temp_file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(temp_file, DATA_FILE)
    return f"Undid last change (restored {files[-1]})."

def main():
    if not any(os.environ.get(p["key_env"]) for p in PROVIDERS):
        raise SystemExit("No API key found. Set OPENROUTER_API_KEY or GROQ_API_KEY first.")

    removed = cleanup_old_tasks()
    print("Jarvis is ready. Type 'quit' to exit.\n")
    if removed:
        print(f"(Cleaned up {removed} finished task(s) older than 24 hours.)")
    print(daily_briefing())
    messages = []

    while True:
        try:
            user_text = input("\nYou: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nJarvis: Goodbye!")
            break
        if not user_text:
            continue
        if user_text.lower() in ("quit", "exit"):
            print("Jarvis: Goodbye!")
            break
        if user_text.lower() in ("/help", "help", "?"):
            print(HELP_TEXT)
            continue
        if user_text.lower() in ("/undo", "undo"):
            print(undo_last_change())
            continue

        messages.append({"role": "user", "content": user_text})

        for step in range(MAX_STEPS):
            reply = call_model(messages)
            if reply is None:
                break
            tool_calls = reply.get("tool_calls") or []
            message = {"role": "assistant", "content": reply.get("content") or ""}
            if tool_calls:
                message["tool_calls"] = tool_calls
            messages.append(message)

            if not tool_calls:
                print("Jarvis:", message["content"])
                break

            for call in tool_calls:
                tool_name = call["function"]["name"]
                result = run_tool(call)
                short = str(result).replace("\n", " ")
                if len(short) > 120:
                    short = short[:120] + "..."
                print(f"  [{tool_name}] {short}")
                tool_content = result
                if len(tool_content) > MAX_TOOL_RESULT_CHARS:
                    tool_content = tool_content[:MAX_TOOL_RESULT_CHARS] + "... (truncated)"
                messages.append({"role": "tool", "tool_call_id": call["id"],
                                 "content": tool_content})
        else:
            print("Jarvis: stopped, too many tool steps.")

        messages = trim_history(messages)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nJarvis: Goodbye!")