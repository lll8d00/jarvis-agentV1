import json
import logging
import os
import time

import requests

import config
from logsetup import setup_logging
from tools import add_idea

POLL_SECONDS = 30


def load_state():
    if not os.path.exists(config.NTFY_STATE_FILE):
        return {"seen": [], "since": None}
    try:
        with open(config.NTFY_STATE_FILE, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {"seen": [], "since": None}
    if not isinstance(data, dict) or "seen" not in data:
        return {"seen": [], "since": None}
    return data


def save_state(state):
    tmp = config.NTFY_STATE_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
    os.replace(tmp, config.NTFY_STATE_FILE)


def parse_lines(text):
    messages = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if obj.get("event") == "message" and obj.get("message"):
            messages.append({"id": obj.get("id", ""), "message": obj["message"]})
    return messages


def poll_once(topic):
    state = load_state()
    params = {"poll": 1}
    if state.get("since"):
        params["since"] = state["since"]
    response = requests.get(f"{config.NTFY_URL}/{topic}/json", params=params, timeout=20)
    response.raise_for_status()
    messages = parse_lines(response.text)
    seen = list(state.get("seen", []))
    seen_set = set(seen)
    added = []
    for m in messages:
        if m["id"] in seen_set:
            continue
        add_idea(m["message"])
        seen.append(m["id"])
        seen_set.add(m["id"])
        added.append(m["message"])
    if messages:
        state["since"] = messages[-1]["id"]
        state["seen"] = seen[-100:]
        save_state(state)
    return added


def main():
    setup_logging()
    logger = logging.getLogger("jarvis")
    topic = os.environ.get("NTFY_TOPIC")
    if not topic:
        raise SystemExit("NTFY_TOPIC is not set in this environment.")
    logger.info("ntfy listener start")
    try:
        while True:
            try:
                for text in poll_once(topic):
                    logger.info("ntfy idea: %s", text)
            except Exception as e:
                logger.warning("ntfy error: %s", type(e).__name__)
            time.sleep(POLL_SECONDS)
    except KeyboardInterrupt:
        print("ntfy listener stopped.")

if __name__ == "__main__":
    main()