from tkinter import messagebox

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
    briefing = daily_briefing()
    if should_remind(briefing):
        messagebox.showinfo("Jarvis reminder", briefing)
    else:
        print("Nothing to remind today.")


if __name__ == "__main__":
    main()