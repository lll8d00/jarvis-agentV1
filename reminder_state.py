import json
import os
from datetime import date, timedelta

import config


def load_state():
    if not os.path.exists(config.STATE_FILE):
        return {}
    try:
        with open(config.STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return data


def save_state(state):
    temp_file = config.STATE_FILE + ".tmp"
    with open(temp_file, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)
    os.replace(temp_file, config.STATE_FILE)


def prune_state(state, keep_days=7):
    limit = (date.today() - timedelta(days=keep_days)).isoformat()
    return {k: v for k, v in state.items() if v >= limit}


def reminded_today(state, task_id):
    return state.get(str(task_id)) == date.today().isoformat()


def mark_reminded(state, task_ids):
    today = date.today().isoformat()
    for tid in task_ids:
        state[str(tid)] = today
    return state