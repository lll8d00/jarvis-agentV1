import json
import config
import requests
from datetime import date, datetime

from dates import parse_date
from storage import (
    load_data, save_data, new_id, find_task, show,
    next_task_id, next_idea_id, 
)
from reminder_state import load_state as load_reminder_state, save_state as save_reminder_state


def _clear_reminded(task_id):
    state = load_reminder_state()
    key = str(task_id)
    if key in state:
        del state[key]
        save_reminder_state(state)


def add_task(text, due=None):
    if not text.strip():
        return "Error: task text is empty."
    due = parse_date(due)
    data = load_data()
    task = {"id": next_task_id(data), "text": text.strip(), "due": due, "done_at": None}
    data["tasks"].append(task)
    save_data(data)
    _clear_reminded(task["id"])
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


def mark_undone(task_id):
    data = load_data()
    task = find_task(data, task_id)
    if not task:
        return f"Error: there is no task #{task_id}."
    if not task["done_at"]:
        return "That task is already not done."
    task["done_at"] = None
    save_data(data)
    return "Marked undone: " + task["text"]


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
    data = load_data()
    task = find_task(data, task_id)
    if not task:
        return f"Error: task #{task_id} was already deleted while waiting for confirmation."
    data["tasks"].remove(task)
    save_data(data)
    return "Deleted."


def _briefing_groups(skip_ids=None):
    today = date.today()
    skip = set(int(x) for x in (skip_ids or []))
    groups = {"OVERDUE MORE THAN 3 DAYS": [], "OVERDUE 2-3 DAYS": [],
              "NOT DONE YESTERDAY": [], "TODAY": []}
    for t in load_data()["tasks"]:
        if t["done_at"] or t["id"] in skip:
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
    return groups


def daily_briefing(skip_ids=None):
    groups = _briefing_groups(skip_ids)
    lines = []
    for title, tasks in groups.items():
        if tasks:
            lines.append(title + ":")
            lines += ["  " + show(t) for t in tasks]
    return "\n".join(lines) or "You're all caught up. Nothing left for today."


def briefing_task_ids(skip_ids=None):
    groups = _briefing_groups(skip_ids)
    return [t["id"] for tasks in groups.values() for t in tasks]


def overdue_long_count():
    today = date.today()
    count = 0
    for t in load_data()["tasks"]:
        if t["done_at"]:
            continue
        late = (today - date.fromisoformat(t["due"])).days
        if late >= 2:
            count += 1
    return count


def add_idea(text):
    if not text.strip():
        return "Error: idea is empty."
    data = load_data()
    data["ideas"].append({"id": next_idea_id(data), "text": text.strip(),
                          "created": date.today().isoformat()})
    save_data(data)
    return "Idea saved."


def search_web(query):
    query = query.strip()
    if not query:
        return "Error: empty search query."
    try:
        response = requests.get(
            "https://api.duckduckgo.com/",
            params={"q": query, "format": "json", "no_html": 1, "skip_disambig": 1},
            timeout=15,
        )
        response.raise_for_status()
        data = response.json()
    except (requests.RequestException, ValueError) as error:
        return f"Error: web search failed ({error})."
    parts = []
    if data.get("Answer"):
        parts.append("Answer: " + data["Answer"])
    if data.get("AbstractText"):
        parts.append("Summary: " + data["AbstractText"])
        if data.get("AbstractURL"):
            parts.append("Source: " + data["AbstractURL"])
    related = []
    for t in (data.get("RelatedTopics") or [])[:5]:
        if "Text" in t and "FirstURL" in t:
            related.append(f"- {t['Text']} ({t['FirstURL']})")
    if related:
        parts.append("Related:\n" + "\n".join(related))
    if not parts:
        return "No results found for: " + query
    return "\n".join(parts)


def search_ideas(keyword=""):
    words = [w[:-1] if len(w) > 3 and w.endswith("s") else w
             for w in keyword.lower().split()]
    found = [i for i in load_data()["ideas"]
             if all(w in i["text"].lower() for w in words)]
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
    data = load_data()
    idea = None
    for item in data["ideas"]:
        if item["id"] == int(idea_id):
            idea = item
            break
    if not idea:
        return f"Error: idea #{idea_id} was already deleted while waiting for confirmation."
    data["ideas"].remove(idea)
    save_data(data)
    return "Idea deleted."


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
    tool("mark_undone", "Mark a task as not done again.", ["task_id"], task_id=ID),  
    tool("mark_done", "Mark a task done.", ["task_id"], task_id=ID),
    tool("reschedule_task", "Move a task to another date.", ["task_id", "due"], task_id=ID, due=DAY),
    tool("delete_task", "Delete a task. The user confirms in the terminal.", ["task_id"], task_id=ID),
    tool("daily_briefing", "Use when asked what to do today or what was missed."),
    tool("add_idea", "Save an idea, keeping the user's own words.", ["text"], text=TEXT),
    tool("delete_idea", "Delete a saved idea. The user confirms in the terminal.", ["idea_id"], idea_id=ID),
    tool("search_ideas", "Find saved ideas. An empty keyword returns all of them.", keyword=TEXT),
    tool("search_web", "Search the web for facts, news or definitions. Use when the user asks about something outside their own data.", ["query"], query=TEXT),
]

# Only functions in this dictionary can ever be run by the model
FUNCTIONS = {f.__name__: f for f in (
    add_task, list_tasks, mark_done, mark_undone, reschedule_task, delete_task,
    daily_briefing, add_idea, search_ideas, delete_idea, search_web)}


def run_tool(call):
    name = call["function"]["name"]
    if name not in FUNCTIONS:
        return "Error: unknown tool: " + name
    try:
        args = json.loads(call["function"].get("arguments") or "{}")
        result = FUNCTIONS[name](**args)
    except Exception as error:
        return f"Error: {error}"
    if name in config.UNTRUSTED_TOOLS:
        return f"{config.UNTRUSTED_OPEN}\n{result}\n{config.UNTRUSTED_CLOSE}"
    return result


def _untrusted_in_turn(messages):
    for m in reversed(messages):
        if m.get("role") == "user":
            return False
        if config.UNTRUSTED_OPEN in (m.get("content") or ""):
            return True
    return False


def confirm_mutation_if_untrusted(messages, call):
    name = call["function"]["name"]
    if name not in config.MUTATING_TOOLS_NEED_CONFIRM:
        return True
    if not _untrusted_in_turn(messages):
        return True
    try:
        args = json.loads(call["function"].get("arguments") or "{}")
    except Exception:
        args = {}
    summary = f"{name} {args}"
    try:
        ans = input(f"⚠️ Untrusted content in this turn. Confirm {summary}? y or n: ").strip().lower()
    except (KeyboardInterrupt, EOFError):
        return False
    return ans == "y"


def run_tool_safe(call, messages):
    if not confirm_mutation_if_untrusted(messages, call):
        return "Declined — untrusted content was in this turn. Ask the user again directly."
    return run_tool(call)