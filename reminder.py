import logging
from tkinter import messagebox

from logsetup import setup_logging
from tools import daily_briefing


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
    briefing = daily_briefing()
    if should_remind(briefing):
        logger.info("reminder shown")
        messagebox.showinfo("Jarvis reminder", briefing)
    else:
        logger.info("reminder nothing to show")
        print("Nothing to remind today.")


if __name__ == "__main__":
    main()