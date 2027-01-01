from datetime import date
import streamlit as st
from jarvisV1 import chat_turn, trim_history
from storage import DataFileCorrupted, load_data, save_data, show
from tools import add_idea, add_task, daily_briefing, mark_done

st.set_page_config(page_title="Jarvis", page_icon="🤖", layout="wide")
st.title("Jarvis")
st.caption("Your personal assistant — tasks, ideas, briefing")

try:
    data = load_data()
except DataFileCorrupted as e:
    st.error(f"Could not load data: {e}")
    st.stop()

tasks = data["tasks"]
ideas = data["ideas"]

col1, col2, col3 = st.columns(3)
col1.metric("Tasks", len(tasks))
col2.metric("Done", sum(1 for t in tasks if t["done_at"]))
col3.metric("Ideas", len(ideas))

st.divider()

st.subheader("Add a task")
with st.form("add_task_form", clear_on_submit=True):
    text = st.text_input("Task text")
    due = st.date_input("Due date", value=date.today())
    submitted = st.form_submit_button("Add task")
    if submitted:
        if text.strip():
            add_task(text, due.isoformat())
            st.rerun()
        else:
            st.warning("Task text cannot be empty.")

st.divider()

st.subheader("Today's briefing")
st.text(daily_briefing())

st.divider()

st.subheader("All tasks")
if not tasks:
    st.info("No tasks yet.")
else:
    for t in tasks:
        c1, c2, c3, c4 = st.columns([6, 1, 1, 1])
        c1.write(show(t))
        if not t["done_at"]:
            if c2.button("Done", key=f"done_{t['id']}"):
                mark_done(t["id"])
                st.rerun()
        else:
            c2.write("✅")
        if c3.button("Delete", key=f"del_{t['id']}"):
            st.session_state["confirm_delete"] = t["id"]
            st.rerun()
        if c4.button("Edit", key=f"edit_{t['id']}"):
            st.session_state["edit_id"] = t["id"]
            st.rerun()

if st.session_state.get("confirm_delete"):
    tid = st.session_state["confirm_delete"]
    st.warning(f"Delete task #{tid}? This cannot be undone from the GUI.")
    y, n = st.columns(2)
    if y.button("Yes, delete", key="confirm_yes"):
        current = load_data()
        current["tasks"] = [x for x in current["tasks"] if x["id"] != tid]
        save_data(current)
        st.session_state.pop("confirm_delete", None)
        st.rerun()
    if n.button("Cancel", key="confirm_no"):
        st.session_state.pop("confirm_delete", None)
        st.rerun()

if st.session_state.get("edit_id"):
    tid = st.session_state["edit_id"]
    task = next((t for t in load_data()["tasks"] if t["id"] == tid), None)
    if task:
        st.markdown(f"### Edit task #{tid}")
        new_text = st.text_input("New text", value=task["text"], key=f"edit_text_{tid}")
        new_due = st.date_input("New due date", value=date.fromisoformat(task["due"]), key=f"edit_due_{tid}")
        if st.button("Save changes", key="edit_save"):
            if not new_text.strip():
                st.warning("Task text cannot be empty.")
            else:
                current = load_data()
                for t in current["tasks"]:
                    if t["id"] == tid:
                        t["text"] = new_text.strip()
                        t["due"] = new_due.isoformat()
                save_data(current)
                st.session_state.pop("edit_id", None)
                st.rerun()
        if st.button("Cancel edit", key="edit_cancel"):
            st.session_state.pop("edit_id", None)
            st.rerun()

st.divider()
st.subheader("Ideas")

with st.form("add_idea_form", clear_on_submit=True):
    idea_text = st.text_input("New idea")
    idea_submitted = st.form_submit_button("Save idea")
    if idea_submitted:
        if idea_text.strip():
            add_idea(idea_text)
            st.rerun()
        else:
            st.warning("Idea cannot be empty.")

if not ideas:
    st.info("No ideas yet.")
else:
    for i in ideas:
        c1, c2 = st.columns([8, 1])
        c1.write(f'#{i["id"]} [{i["created"]}] {i["text"]}')
        if c2.button("Delete", key=f"delidea_{i['id']}"):
            st.session_state["confirm_delete_idea"] = i["id"]
            st.rerun()

if st.session_state.get("confirm_delete_idea"):
    iid = st.session_state["confirm_delete_idea"]
    st.warning(f"Delete idea #{iid}?")
    y, n = st.columns(2)
    if y.button("Yes, delete idea", key="confirm_idea_yes"):
        current = load_data()
        current["ideas"] = [x for x in current["ideas"] if x["id"] != iid]
        save_data(current)
        st.session_state.pop("confirm_delete_idea", None)
        st.rerun()
    if n.button("Cancel idea delete", key="confirm_idea_no"):
        st.session_state.pop("confirm_delete_idea", None)
        st.rerun()
st.divider()
st.subheader("Chat with Jarvis")

if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = []
if "chat_display" not in st.session_state:
    st.session_state.chat_display = []

for m in st.session_state.chat_display:
    with st.chat_message(m["role"]):
        st.write(m["content"])


prompt = st.chat_input("Ask Jarvis...")
if prompt:
    st.session_state.chat_display.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.write(prompt)
    with st.chat_message("assistant"):
        with st.spinner("Jarvis is thinking..."):
            import builtins
            original_input = builtins.input
            builtins.input = lambda *args, **kwargs: "n"
            try:
                reply = chat_turn(st.session_state.chat_messages, prompt)
            finally:
                builtins.input = original_input
        st.write(reply)
    st.session_state.chat_display.append({"role": "assistant", "content": reply})
    st.session_state.chat_messages = trim_history(st.session_state.chat_messages)
    st.session_state.chat_display = st.session_state.chat_display[-40:]
    st.rerun()