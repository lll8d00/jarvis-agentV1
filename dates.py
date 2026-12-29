from datetime import date, timedelta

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
    is_this = False
    if text.startswith("next "):
        add_week = True
        text = text[5:].strip()
    elif text.startswith("this "):
        is_this = True
        text = text[5:].strip()
    if text in WEEKDAYS:
        target = WEEKDAYS.index(text)
        days_ahead = (target - today.weekday()) % 7
        if days_ahead == 0 and not is_this:
            days_ahead = 7
        if add_week:
            days_ahead += 7
        return (today + timedelta(days=days_ahead)).isoformat()
    return date.fromisoformat(text).isoformat()
