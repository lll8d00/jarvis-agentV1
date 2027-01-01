from tkinter import messagebox


def _safe(text):
    for quote in '"“”„':
        text = text.replace(quote, "'")
    return text.replace("$", "＄").replace("`", "'").replace("]]>", "]] >")


def notify(title, message):
    try:
        from winotify import Notification
        toast = Notification(
            app_id="Jarvis",
            title=_safe(title),
            msg=_safe(message),
            duration="short",
        )
        toast.show()
        return "toast"
    except Exception:
        messagebox.showinfo(title, message)
        return "popup"