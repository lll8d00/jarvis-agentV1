import logging
from tkinter import messagebox

from logsetup import setup_logging
from reminder_state import (
    load_state, save_state, prune_state, reminded_today, mark_reminded,
)
from tools import daily_briefing, briefing_task_ids


def should_remind(briefing):
    headers = (
        "TODAY:",
        "NOT DONE YESTERDAY:",
        "OVERDUE 2-3 DAYS:",
        "OVERDUE MORE THAN 3 DAYS:",
    )
    return any(h in briefing for h in headers)


def main():
    setup_logging()
    logger = logging.getLogger("jarvis")
    state = prune_state(load_state())
    today_ids = [k for k in state if reminded_today(state, k)]
    briefing = daily_briefing(skip_ids=today_ids)
    if should_remind(briefing):
        logger.info("reminder shown")
        messagebox.showinfo("Jarvis reminder", briefing)
        shown_ids = briefing_task_ids(skip_ids=today_ids)
        state = mark_reminded(state, shown_ids)
        save_state(state)
    else:
        logger.info("reminder nothing to show")
        print("Nothing to remind today.")


if __name__ == "__main__":
    main()