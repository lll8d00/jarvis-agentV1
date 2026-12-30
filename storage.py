import json
import os
import shutil
from datetime import datetime, timedelta

import config
class DataFileCorrupted(Exception):
    pass


def backup_files():
    if not os.path.isdir(config.BACKUP_DIR):
        return []
    return sorted(
        f for f in os.listdir(config.BACKUP_DIR)
        if f.startswith("jarvis_data_") and f.endswith(".json")
    )


def make_dated_backup():
    os.makedirs(config.BACKUP_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    target = os.path.join(config.BACKUP_DIR, f"jarvis_data_{stamp}.json")
    shutil.copy(config.DATA_FILE, target)
    files = backup_files()
    for old in files[:-config.BACKUP_KEEP]:
        os.remove(os.path.join(config.BACKUP_DIR, old))


def load_data():
    if not os.path.exists(config.DATA_FILE):
        return {"next_id": 1, "tasks": [], "ideas": []}
    try:
        with open(config.DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as error:
        raise DataFileCorrupted(f"Data file is corrupted or unreadable: {error}")


def save_data(data):
    if os.path.exists(config.DATA_FILE):
        make_dated_backup()
        shutil.copy(config.DATA_FILE, config.BACKUP_FILE)
    temp_file = config.DATA_FILE + ".tmp"
    with open(temp_file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(temp_file, config.DATA_FILE)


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


def next_task_id(data):
    return max((t["id"] for t in data["tasks"]), default=0) + 1


def next_idea_id(data):
    return max((i["id"] for i in data["ideas"]), default=0) + 1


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


def undo_last_change():
    if not os.path.isdir(config.BACKUP_DIR):
        return "No backups available to undo."
    files = backup_files()
    if not files:
        return "No backups available to undo."
    latest = os.path.join(config.BACKUP_DIR, files[-1])
    try:
        with open(latest, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as error:
        return f"Error: could not read backup ({error})."
    temp_file = config.DATA_FILE + ".tmp"
    with open(temp_file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(temp_file, config.DATA_FILE)
    return f"Undid last change (restored {files[-1]})."

def load_data():
    if not os.path.exists(config.DATA_FILE):
        return {"next_id": 1, "tasks": [], "ideas": []}
    try:
        with open(config.DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as error:
        raise DataFileCorrupted(f"Data file is corrupted or unreadable: {error}")
    if not data["tasks"] and not data["ideas"]:
        data["next_id"] = 1
    return data

def check_startup_data():
    try:
        load_data()
        return True
    except DataFileCorrupted as error:
        print("Warning:", error)
        try:
            answer = input("Restore from the most recent backup? type y or n: ").strip().lower()
        except (KeyboardInterrupt, EOFError):
            return False
        if answer != "y":
            return False
        shutil.copy(config.DATA_FILE, config.DATA_FILE + ".corrupt")  # NEW
        print(undo_last_change())
        try:
            load_data()
            return True
        except DataFileCorrupted:
            print("Restore failed — no usable backup found.")
            return False