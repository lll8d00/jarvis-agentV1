from tkinter import messagebox


def notify(title, message):
    try:
        from winotify import Notification
        toast = Notification(
            app_id="Jarvis",
            title=title,
            msg=message,
            duration="short",
        )
        toast.show()
        return "toast"
    except Exception:
        messagebox.showinfo(title, message)
        return "popup"