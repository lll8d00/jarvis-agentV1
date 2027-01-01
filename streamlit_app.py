import streamlit as st

from storage import DataFileCorrupted, load_data, show
from tools import daily_briefing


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

st.subheader("Today's briefing")
st.text(daily_briefing())

st.divider()

st.subheader("All tasks")
if not tasks:
    st.info("No tasks yet.")
else:
    st.text("\n".join(show(t) for t in tasks))