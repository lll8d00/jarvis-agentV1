import json
import os
import shutil
import requests

MODEL = "nvidia/nemotron-3.5-lightning:free"
MAX_STEPS = 6
MAX_HISTORY = 30

TASKS_FILE = "tasks_test.txt"
BACKUP_FILE = "tasks_test.txt.bak"
DONE_PREFIX = "[DONE] "


def backup_tasks():
    if os.path.exists(TASKS_FILE):
        shutil.copy(TASKS_FILE, BACKUP_FILE)


def load_tasks():
    if not os.path.exists(TASKS_FILE):
        return []
    with open(TASKS_FILE, "r", encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]


def save_tasks(tasks):
    backup_tasks()
    with open(TASKS_FILE, "w", encoding="utf-8") as f:
        for task in tasks:
            f.write(task + "\n")

def list_tasks():
    tasks = load_tasks()
    if not tasks:
        return "No tasks yet."
    lines = []
    for i, task in enumerate(tasks, start=1):
        lines.append(f"{i}. {task}")
    return "\n".join(lines)


def add_task(task_text):
    task_text = task_text.strip()
    if not task_text:
        return "Error: task text is empty."
    tasks = load_tasks()
    tasks.append(task_text)
    save_tasks(tasks)
    return f"Added task: {task_text}"

def mark_done(task_number):
    try:
        number = int(task_number)
    except (TypeError, ValueError):
        return "Error: task number must be a whole number."
    tasks = load_tasks()
    if number < 1 or number > len(tasks):
        return f"Error: there is no task {number}."
    index = number - 1
    if tasks[index].startswith(DONE_PREFIX):
        return f"Task {number} is already done."
    tasks[index] = DONE_PREFIX + tasks[index]
    save_tasks(tasks)
    return f"Marked task {number} as done."


def delete_task(task_number):
    try:
        number = int(task_number)
    except (TypeError, ValueError):
        return "Error: task number must be a whole number."
    tasks = load_tasks()
    if number < 1 or number > len(tasks):
        return f"Error: there is no task {number}."
    target = tasks[number - 1]
    answer = input(f'Delete task {number} "{target}"? type y or n: ').strip().lower()
    if answer != "y":
        return "Deletion cancelled by user."
    tasks.pop(number - 1)
    save_tasks(tasks)
    return f"Deleted task {number}."

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "list_tasks",
            "description": "List all tasks with their numbers. Use before marking done or deleting so you know the right number.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "add_task",
            "description": "Add a new task to the to-do list.",
            "parameters": {
                "type": "object",
                "properties": {
                    "task_text": {"type": "string", "description": "The text of the new task"},
                },
                "required": ["task_text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "mark_done",
            "description": "Mark an existing task as done using its task number.",
            "parameters": {
                "type": "object",
                "properties": {
                    "task_number": {"type": "integer", "description": "The number of the task to mark done"},
                },
                "required": ["task_number"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delete_task",
            "description": "Delete an existing task using its task number. The user will be asked to confirm.",
            "parameters": {
                "type": "object",
                "properties": {
                    "task_number": {"type": "integer", "description": "The number of the task to delete"},
                },
                "required": ["task_number"],
            },
        },
    },
]

def run_tool(tool_calls):
    results = []
    for call in tool_calls:
        call_id = call["id"]
        name = call["function"]["name"]
        raw_args = call["function"].get("arguments") or "{}"

        try:
            args = json.loads(raw_args)
            if not isinstance(args, dict):
                args = {}
        except json.JSONDecodeError:
            results.append((call_id, "Error: invalid JSON arguments."))
            continue

        if name == "list_tasks":
            value = list_tasks()
        elif name == "add_task":
            if "task_text" not in args:
                value = "Error: missing task_text."
            else:
                value = add_task(args["task_text"])
        elif name == "mark_done":
            if "task_number" not in args:
                value = "Error: missing task_number."
            else:
                value = mark_done(args["task_number"])
        elif name == "delete_task":
            if "task_number" not in args:
                value = "Error: missing task_number."
            else:
                value = delete_task(args["task_number"])
        else:
            value = "Error: unknown tool: " + name

        results.append((call_id, str(value)))
    return results

SYSTEM_PROMPT = (
    "You are a warm, friendly personal to-do assistant that feels human. "
    "Talk naturally like a helpful friend, not a robot. "
    "Keep replies short (1-2 sentences) and encouraging. "
    "Always use the provided tools to manage tasks. "
    "If you need a task number, call list_tasks first. "
    "Use the correct number for mark_done or delete_task; deleting asks the user to confirm in the terminal. "
    "When a task is done, celebrate the small win naturally, and ask if they need anything else."
)


def trim_history(messages):
    if len(messages) <= MAX_HISTORY:
        return messages
    system_message = messages[0]
    kept = messages[1:]
    while len(kept) + 1 > MAX_HISTORY:
        kept.pop(0)
    while kept and kept[0].get("role") != "user":
        kept.pop(0)
    return [system_message] + kept


def call_model(messages, key):
    headers = {
        "Authorization": "Bearer " + key,
        "Content-Type": "application/json",
    }
    data = {
        "model": MODEL,
        "messages": messages,
        "tools": TOOLS,
    }
    response = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers=headers,
        json=data,
        timeout=60,
    )
    if response.status_code != 200:
        print("Error status:", response.status_code)
        print("Error body:", response.text)
        return None
    return response.json()


def main():
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise SystemExit("OPENROUTER_API_KEY is not set in this terminal.")

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    print("Smart To-Do Agent. Type 'quit' to exit.")

    while True:
        user_text = input("\nYou: ").strip()
        if not user_text:
            continue
        if user_text.lower() in ("quit", "exit"):
            print("Agent: Goodbye!")
            break

        messages.append({"role": "user", "content": user_text})

        for step in range(1, MAX_STEPS + 1):
            body = call_model(messages, key)
            if body is None:
                print("Agent: (API error — see message above.)")
                break

            raw_message = body["choices"][0]["message"]
            tool_calls = raw_message.get("tool_calls") or []
            content = raw_message.get("content")

            assistant_message = {"role": "assistant"}
            if content:
                assistant_message["content"] = content
            if tool_calls:
                assistant_message["tool_calls"] = tool_calls
            messages.append(assistant_message)

            if not tool_calls:
                print("Agent:", content)
                break

            results = run_tool(tool_calls)
            for call_id, value in results:
                messages.append({
                    "role": "tool",
                    "tool_call_id": call_id,
                    "content": str(value),
                })
        else:
            print("Agent: stopped — reached max steps for this turn.")
            messages.append({"role": "assistant", "content": "(stopped: too many tool steps)"})

        messages = trim_history(messages)


if __name__ == "__main__":
    main()