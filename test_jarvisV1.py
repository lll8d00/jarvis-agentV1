import json
import os
from datetime import date, datetime, timedelta

import pytest

import jarvisV1 as j
import reminder
import config


@pytest.fixture(autouse=True)
def isolated_data(tmp_path, monkeypatch):
    data_file = tmp_path / "jarvis_data.json"
    monkeypatch.setattr(config, "DATA_FILE", str(data_file))
    monkeypatch.setattr(config, "BACKUP_FILE", str(data_file) + ".bak")
    monkeypatch.setattr(config, "BACKUP_DIR", str(tmp_path / "backups"))
    monkeypatch.setattr(config, "STATE_FILE", str(tmp_path / "reminder_state.json"))
    monkeypatch.setattr(config, "NTFY_STATE_FILE", str(tmp_path / "ntfy_state.json"))
    monkeypatch.setattr(config, "STATUS_FILE", str(tmp_path / "runner_status.json"))
    monkeypatch.setattr(config, "LOG_FILE", str(tmp_path / "jarvis.log"))

def test_help_text_has_key_commands():

    assert "/help" in j.HELP_TEXT
    assert "/undo" in j.HELP_TEXT
    assert "/today" in j.HELP_TEXT
    assert "/ideas" in j.HELP_TEXT
    assert "quit" in j.HELP_TEXT
    assert "due friday" in j.HELP_TEXT
def test_parse_date_today():
    assert j.parse_date("today") == date.today().isoformat()


def test_parse_date_tomorrow():
    assert j.parse_date("tomorrow") == (date.today() + timedelta(days=1)).isoformat()


def test_parse_date_empty_is_today():
    assert j.parse_date("") == date.today().isoformat()


def test_parse_date_iso_passthrough():
    assert j.parse_date("2027-01-05") == "2027-01-05"


def test_parse_date_weekday_is_coming_friday():
    result = date.fromisoformat(j.parse_date("friday"))
    assert result.weekday() == 4
    assert 1 <= (result - date.today()).days <= 7


def test_parse_date_next_friday_is_one_week_later():
    this_friday = date.fromisoformat(j.parse_date("friday"))
    next_friday = date.fromisoformat(j.parse_date("next friday"))
    assert (next_friday - this_friday).days == 7

def test_parse_date_this_friday_equals_friday():
    if date.today().weekday() == 4:
        assert j.parse_date("this friday") == date.today().isoformat()
    else:
        assert j.parse_date("this friday") == j.parse_date("friday")


def test_parse_date_bad_raises_value_error():
    with pytest.raises(ValueError):
        j.parse_date("not-a-date")


def test_save_and_load_roundtrip():
    data = {
        "next_id": 2,
        "tasks": [{"id": 1, "text": "task one", "due": "2026-12-29", "done_at": None}],
        "ideas": [],
    }
    j.save_data(data)
    assert j.load_data() == data


def test_save_is_atomic_and_leaves_no_tmp():
    j.save_data({"next_id": 1, "tasks": [], "ideas": []})
    j.save_data({"next_id": 1, "tasks": [], "ideas": []})
    assert os.path.exists(config.DATA_FILE)
    assert not os.path.exists(config.DATA_FILE + ".tmp")
    assert os.path.exists(config.BACKUP_FILE)


def test_dated_backups_retention_keeps_newest_seven():
    j.save_data({"next_id": 1, "tasks": [], "ideas": []})
    os.makedirs(config.BACKUP_DIR, exist_ok=True)
    for i in range(10):
        open(os.path.join(config.BACKUP_DIR, f"jarvis_data_20200101-0000{i:02d}-000000.json"), "w").close()
    j.save_data(j.load_data())
    assert len(os.listdir(config.BACKUP_DIR)) == config.BACKUP_KEEP


def test_load_data_is_pure_read_no_cleanup():
    old_done = (datetime.now() - timedelta(hours=25)).isoformat()
    data = {
        "next_id": 2,
        "tasks": [{"id": 1, "text": "old done", "due": "2026-12-01", "done_at": old_done}],
        "ideas": [],
    }
    j.save_data(data)
    assert len(j.load_data()["tasks"]) == 1


def test_cleanup_old_tasks_removes_only_old_done():
    old_done = (datetime.now() - timedelta(hours=25)).isoformat()
    recent_done = (datetime.now() - timedelta(hours=1)).isoformat()
    data = {
        "next_id": 4,
        "tasks": [
            {"id": 1, "text": "old done", "due": "2026-12-01", "done_at": old_done},
            {"id": 2, "text": "recent done", "due": "2026-12-01", "done_at": recent_done},
            {"id": 3, "text": "pending", "due": "2026-12-01", "done_at": None},
        ],
        "ideas": [],
    }
    j.save_data(data)
    assert j.cleanup_old_tasks() == 1
    texts = [t["text"] for t in j.load_data()["tasks"]]
    assert texts == ["recent done", "pending"]


def test_cleanup_old_tasks_nothing_to_remove():
    j.add_task("recent task")
    assert j.cleanup_old_tasks() == 0


def test_daily_briefing_groups_and_excludes_done():
    today = date.today()
    data = {
        "next_id": 6,
        "tasks": [
            {"id": 1, "text": "t-today", "due": today.isoformat(), "done_at": None},
            {"id": 2, "text": "t-yesterday", "due": (today - timedelta(days=1)).isoformat(), "done_at": None},
            {"id": 3, "text": "t-3d", "due": (today - timedelta(days=3)).isoformat(), "done_at": None},
            {"id": 4, "text": "t-5d", "due": (today - timedelta(days=5)).isoformat(), "done_at": None},
            {"id": 5, "text": "t-done", "due": today.isoformat(), "done_at": datetime.now().isoformat()},
        ],
        "ideas": [],
    }
    j.save_data(data)
    brief = j.daily_briefing()
    assert "TODAY:" in brief
    assert "t-today" in brief
    assert "NOT DONE YESTERDAY:" in brief
    assert "t-yesterday" in brief
    assert "OVERDUE 2-3 DAYS:" in brief
    assert "t-3d" in brief
    assert "OVERDUE MORE THAN 3 DAYS:" in brief
    assert "t-5d" in brief
    assert "t-done" not in brief
    assert "\nTOOLS" not in brief


def test_daily_briefing_empty_fallback():
    assert "caught up" in j.daily_briefing().lower()


def test_list_tasks_only_undone_string_false_is_ignored():
    data = {
        "next_id": 3,
        "tasks": [
            {"id": 1, "text": "alpha", "due": "2026-12-29", "done_at": None},
            {"id": 2, "text": "beta", "due": "2026-12-29", "done_at": datetime.now().isoformat()},
        ],
        "ideas": [],
    }
    j.save_data(data)
    out = j.list_tasks(only_undone="false")
    assert "alpha" in out and "beta" in out
    out_true = j.list_tasks(only_undone=True)
    assert "alpha" in out_true
    assert "beta" not in out_true


def test_add_task_accepts_tomorrow_word():
    result = j.add_task("smart date", "tomorrow")
    expected = (date.today() + timedelta(days=1)).isoformat()
    assert expected in result


def test_add_task_rejects_empty_text():
    assert "empty" in j.add_task("   ").lower()


def test_reschedule_task_word():
    j.add_task("move me")
    tid = j.load_data()["tasks"][0]["id"]
    result = j.reschedule_task(tid, "tomorrow")
    assert "Moved" in result
    assert j.load_data()["tasks"][0]["due"] == (date.today() + timedelta(days=1)).isoformat()


def test_run_tool_unknown_tool():
    call = {"id": "1", "function": {"name": "does_not_exist", "arguments": "{}"}}
    assert "unknown tool" in j.run_tool(call).lower()


def test_run_tool_bad_json():
    call = {"id": "1", "function": {"name": "list_tasks", "arguments": "{not json"}}
    assert "error" in j.run_tool(call).lower()


def test_run_tool_add_and_list():
    call_add = {"id": "1", "function": {"name": "add_task", "arguments": json.dumps({"text": "from test"})}}
    assert "Added" in j.run_tool(call_add)
    call_list = {"id": "2", "function": {"name": "list_tasks", "arguments": "{}"}}
    assert "from test" in j.run_tool(call_list)


def test_delete_task_cancel_keeps_task(monkeypatch):
    j.add_task("to delete")
    task_id = j.load_data()["tasks"][0]["id"]
    monkeypatch.setattr("builtins.input", lambda _prompt="": "n")
    result = j.delete_task(task_id)
    assert "cancelled" in result.lower()
    assert len(j.load_data()["tasks"]) == 1


def test_delete_task_confirm_removes_task(monkeypatch):
    j.add_task("to delete")
    task_id = j.load_data()["tasks"][0]["id"]
    monkeypatch.setattr("builtins.input", lambda _prompt="": "y")
    assert j.delete_task(task_id) == "Deleted."
    assert j.load_data()["tasks"] == []


def test_delete_idea_cancel_keeps_idea(monkeypatch):
    j.add_idea("idea to delete")
    idea_id = j.load_data()["ideas"][0]["id"]
    monkeypatch.setattr("builtins.input", lambda _prompt="": "n")
    result = j.delete_idea(idea_id)
    assert "cancelled" in result.lower()
    assert len(j.load_data()["ideas"]) == 1

def test_undo_restores_previous_state():
    j.save_data({"next_id": 2, "tasks": [{"id": 1, "text": "original", "due": "2026-12-29", "done_at": None}], "ideas": []})
    j.save_data({"next_id": 2, "tasks": [{"id": 1, "text": "changed", "due": "2026-12-29", "done_at": None}], "ideas": []})
    result = j.undo_last_change()
    assert "restored" in result.lower()
    assert j.load_data()["tasks"][0]["text"] == "original"


def test_undo_twice_is_idempotent():
    j.save_data({"next_id": 1, "tasks": [], "ideas": []})
    j.save_data({"next_id": 2, "tasks": [{"id": 1, "text": "x", "due": "2026-12-29", "done_at": None}], "ideas": []})
    j.undo_last_change()
    first = j.load_data()
    j.undo_last_change()
    second = j.load_data()
    assert first == second


def test_undo_without_backups():
    assert "no backups" in j.undo_last_change().lower()

def test_trim_history_keeps_user_boundary():
    msgs = [{"role": "user", "content": "u0"}, {"role": "assistant", "content": "a0"}]
    for i in range(1, 20):
        msgs.append({"role": "user", "content": f"u{i}"})
        msgs.append({"role": "assistant", "content": f"a{i}"})
    trimmed = j.trim_history(msgs)
    assert len(trimmed) <= j.MAX_HISTORY
    assert trimmed[0]["role"] == "user"
def test_read_tool_is_shown_in_full():
    text = "\n".join(f"#{i} idea" for i in range(300))
    assert "#299 idea" in j.preview("search_ideas", text)


def test_model_copy_is_cut_on_a_whole_line():
    text = "\n".join(f"#{i} idea" for i in range(300))
    sent = j.for_model(text)
    assert len(sent) < len(text)
    assert all(line.endswith(" idea") for line in sent.split("\n")[:-1])


def test_trim_history_keeps_whole_long_latest_turn():
    msgs = [{"role": "user", "content": "start"}]
    for i in range(15):
        msgs.append({
            "role": "assistant",
            "content": "",
            "tool_calls": [{"id": str(i), "function": {"name": "list_tasks", "arguments": "{}"}}],
        })
        msgs.append({"role": "tool", "tool_call_id": str(i), "content": "result " + str(i)})
    trimmed = j.trim_history(msgs)
    assert trimmed[0]["role"] == "user"
    assert trimmed[0]["content"] == "start"
    assert len(trimmed) == len(msgs)


def test_trim_history_short_history_unchanged():
    msgs = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}]
    assert j.trim_history(msgs) == msgs

def test_stray_file_in_backups_is_not_deleted():
    j.save_data({"next_id": 1, "tasks": [], "ideas": []})
    os.makedirs(config.BACKUP_DIR, exist_ok=True)
    stray = os.path.join(config.BACKUP_DIR, "aaa_stray.txt")
    open(stray, "w").close()
    for _ in range(10):
        j.save_data(j.load_data())
    assert os.path.exists(stray)


def test_undo_ignores_non_backup_json():
    j.save_data({"next_id": 2, "tasks": [{"id": 1, "text": "original", "due": "2026-12-29", "done_at": None}], "ideas": []})
    j.save_data({"next_id": 2, "tasks": [{"id": 1, "text": "changed", "due": "2026-12-29", "done_at": None}], "ideas": []})
    stray = os.path.join(config.BACKUP_DIR, "zzz_not_backup.json")
    with open(stray, "w", encoding="utf-8") as f:
        f.write('{"next_id": 99, "tasks": [{"id": 99, "text": "stray", "due": "2026-12-29", "done_at": null}], "ideas": []}')
    j.undo_last_change()
    assert j.load_data()["tasks"][0]["text"] == "original"

def test_undo_clears_chat_history():
    j.save_data({"next_id": 2, "tasks": [{"id": 1, "text": "original", "due": "2026-12-29", "done_at": None}], "ideas": []})
    j.save_data({"next_id": 2, "tasks": [{"id": 1, "text": "changed", "due": "2026-12-29", "done_at": None}], "ideas": []})
    messages = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}]
    out = j.handle_undo(messages)
    assert "restored" in out.lower()
    assert messages == []


def test_undo_without_backups_keeps_history():
    messages = [{"role": "user", "content": "hi"}]
    out = j.handle_undo(messages)
    assert "no backups" in out.lower()
    assert len(messages) == 1

def test_this_friday_on_a_friday_means_today(monkeypatch):
    import dates

    class FakeDate(date):
        @classmethod
        def today(cls):
            return cls(2026, 12, 25)

    monkeypatch.setattr(dates, "date", FakeDate)
    assert dates.parse_date("this friday") == "2026-12-25"
    assert dates.parse_date("friday") == "2027-01-01"
    assert dates.parse_date("next friday") == "2027-01-08"

def test_load_data_corrupt_raises_clear_error():
    with open(config.DATA_FILE, "w", encoding="utf-8") as f:
        f.write("{not valid json")
    with pytest.raises(j.DataFileCorrupted):
        j.load_data()


def test_startup_recovers_corrupt_file_from_backup(monkeypatch):
    j.save_data({"next_id": 2, "tasks": [{"id": 1, "text": "good", "due": "2026-12-29", "done_at": None}], "ideas": []})
    j.save_data({"next_id": 2, "tasks": [{"id": 1, "text": "good2", "due": "2026-12-29", "done_at": None}], "ideas": []})
    with open(config.DATA_FILE, "w", encoding="utf-8") as f:
        f.write("corrupt")
    monkeypatch.setattr("builtins.input", lambda _prompt="": "y")
    assert j.check_startup_data() is True
    assert j.load_data()["tasks"][0]["text"] == "good"


def test_startup_declines_restore(monkeypatch):
    with open(config.DATA_FILE, "w", encoding="utf-8") as f:
        f.write("corrupt")
    monkeypatch.setattr("builtins.input", lambda _prompt="": "n")
    assert j.check_startup_data() is False

def test_search_ideas_handles_plurals():
    j.add_idea("a photo series on night markets")
    assert "photo series" in j.search_ideas("photos")
    assert "photo series" in j.search_ideas("market photo")

def test_call_model_gives_up_when_time_cap_reached(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(j, "PROVIDERS", [
        {"name": "p", "url": "http://x", "key_env": "OPENROUTER_API_KEY", "models": ["m"]},
    ])
    clock = {"n": 0}
    def fake_time():
        clock["n"] += 1
        return 0.0 if clock["n"] == 1 else 1000.0
    monkeypatch.setattr(j.time, "time", fake_time)
    called = {"post": False}
    def fake_post(*a, **k):
        called["post"] = True
        return None
    monkeypatch.setattr(j.requests, "post", fake_post)
    assert j.call_model([{"role": "user", "content": "hi"}]) is None
    assert called["post"] is False  

def test_save_data_keeps_old_file_if_replace_fails(monkeypatch):
    j.save_data({"next_id": 2, "tasks": [{"id": 1, "text": "keep me", "due": "2026-12-29", "done_at": None}], "ideas": []})

    def boom(src, dst):
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(OSError):
        j.save_data({"next_id": 2, "tasks": [], "ideas": []})
    assert j.load_data()["tasks"][0]["text"] == "keep me"


def test_undo_picks_newest_of_three_backups():
    j.save_data({"next_id": 2, "tasks": [{"id": 1, "text": "v1", "due": "2026-12-29", "done_at": None}], "ideas": []})
    j.save_data({"next_id": 2, "tasks": [{"id": 1, "text": "v2", "due": "2026-12-29", "done_at": None}], "ideas": []})
    j.save_data({"next_id": 2, "tasks": [{"id": 1, "text": "v3", "due": "2026-12-29", "done_at": None}], "ideas": []})
    result = j.undo_last_change()
    assert "restored" in result.lower()
    assert j.load_data()["tasks"][0]["text"] == "v2"  

def test_setup_logging_writes_to_file(tmp_path, monkeypatch):
    import logsetup
    monkeypatch.setattr(config, "LOG_FILE", str(tmp_path / "jarvis.log"))
    logger = logsetup.setup_logging()
    logger.info("hello test")
    for handler in logger.handlers:
        handler.flush()
    assert "hello test" in (tmp_path / "jarvis.log").read_text(encoding="utf-8")

def test_greetings_list_has_multiple_options():
    assert isinstance(j.GREETINGS, list)
    assert len(j.GREETINGS) >= 3


def test_overdue_long_count_only_counts_2plus_days():
    today = date.today()
    data = {
        "next_id": 4,
        "tasks": [
            {"id": 1, "text": "long overdue", "due": (today - timedelta(days=3)).isoformat(), "done_at": None},
            {"id": 2, "text": "yesterday", "due": (today - timedelta(days=1)).isoformat(), "done_at": None},
            {"id": 3, "text": "today", "due": today.isoformat(), "done_at": None},
        ],
        "ideas": [],
    }
    j.save_data(data)
    assert j.overdue_long_count() == 1


def test_task_ids_reset_when_tasks_cleared_even_if_ideas_exist():
    j.save_data({
        "next_id": 42,
        "tasks": [],
        "ideas": [{"id": 4, "text": "an idea", "created": "2026-12-29"}],
    })
    assert "#1 " in j.add_task("first task")


def test_new_task_gets_id_1_after_everything_empty():
    j.save_data({"next_id": 42, "tasks": [], "ideas": []})
    assert "#1 " in j.add_task("first")

def test_idea_ids_reset_when_ideas_cleared():
    j.save_data({
        "next_id": 99,
        "tasks": [{"id": 3, "text": "a task", "due": "2026-12-31", "done_at": None}],
        "ideas": [],
    })
    j.add_idea("new idea")
    assert j.load_data()["ideas"][0]["id"] == 1

def test_should_remind_true_for_today_header():
    assert reminder.should_remind("TODAY:\n  #1 clean up my room (due 2026-12-31, not done)") is True


def test_should_remind_false_for_caught_up():
    assert reminder.should_remind("You're all caught up. Nothing left for today.") is False


def test_daily_briefing_skips_given_ids():
    today = date.today()
    j.save_data({
        "next_id": 3,
        "tasks": [
            {"id": 1, "text": "alpha", "due": today.isoformat(), "done_at": None},
            {"id": 2, "text": "beta", "due": today.isoformat(), "done_at": None},
        ],
        "ideas": [],
    })
    brief = j.daily_briefing(skip_ids=[1])
    assert "alpha" not in brief
    assert "beta" in brief


def test_state_roundtrip():
    import reminder_state as rs
    state = {"1": "2026-12-31", "2": "2026-12-30"}
    rs.save_state(state)
    assert rs.load_state() == state


def test_state_prune_removes_old():
    import reminder_state as rs
    pruned = rs.prune_state({"1": "2020-01-01", "2": date.today().isoformat()})
    assert "1" not in pruned
    assert "2" in pruned


def test_mark_reminded_and_reminded_today():
    import reminder_state as rs
    state = rs.mark_reminded({}, [1, 2])
    assert rs.reminded_today(state, 1) is True
    assert rs.reminded_today(state, 2) is True
    assert rs.reminded_today(state, 99) is False


def test_state_load_missing_returns_empty():
    import reminder_state as rs
    assert rs.load_state() == {}


def test_reminder_skips_already_reminded_task():
    import reminder_state as rs
    import reminder
    today = date.today()
    j.save_data({
        "next_id": 2,
        "tasks": [{"id": 1, "text": "only", "due": today.isoformat(), "done_at": None}],
        "ideas": [],
    })
    state = rs.mark_reminded({}, [1])
    today_ids = [k for k in state if rs.reminded_today(state, k)]
    brief = j.daily_briefing(skip_ids=today_ids)
    assert reminder.should_remind(brief) is False


def test_reminder_main_marks_and_dedupes(monkeypatch):
    import reminder
    import reminder_state as rs
    today = date.today()
    j.save_data({
        "next_id": 2,
        "tasks": [{"id": 1, "text": "only", "due": today.isoformat(), "done_at": None}],
        "ideas": [],
    })
    shown = []
    monkeypatch.setattr(reminder, "notify",
                        lambda title, text: shown.append(text))
    reminder.main()
    assert len(shown) == 1
    assert "only" in shown[0]
    assert rs.reminded_today(rs.load_state(), 1) is True
    shown.clear()
    reminder.main()
    assert shown == []

def test_briefing_task_ids_returns_ids():
    today = date.today()
    j.save_data({
        "next_id": 3,
        "tasks": [
            {"id": 1, "text": "alpha", "due": today.isoformat(), "done_at": None},
            {"id": 2, "text": "beta", "due": today.isoformat(), "done_at": None},
        ],
        "ideas": [],
    })
    assert j.briefing_task_ids() == [1, 2]

def test_runner_write_status(tmp_path, monkeypatch):
    import runner
    monkeypatch.setattr(config, "STATUS_FILE", str(tmp_path / "runner_status.json"))
    runner.write_status({"last_heartbeat": "2027-01-02T12:00:00"})
    assert "last_heartbeat" in open(config.STATUS_FILE, encoding="utf-8").read()

def test_ntfy_parse_lines_filters_events():
    import ntfy_listener as nl
    raw = '{"event":"open","id":"a"}\n{"event":"message","id":"x1","message":"hello"}\nnotjson\n{"event":"message","id":"x2","message":"world"}'
    msgs = nl.parse_lines(raw)
    assert [m["id"] for m in msgs] == ["x1", "x2"]
    assert msgs[0]["message"] == "hello"


def test_ntfy_poll_once_dedupes(monkeypatch):
    import ntfy_listener as nl
    import requests as rq

    class FakeResp:
        text = '{"event":"message","id":"m1","message":"from phone"}'

        def raise_for_status(self):
            pass

    calls = []
    monkeypatch.setattr(rq, "get", lambda *a, **k: calls.append(1) or FakeResp())
    added1 = nl.poll_once("testtopic")
    added2 = nl.poll_once("testtopic")
    assert added1 == ["from phone"]
    assert added2 == []

def test_search_web_formats_response(monkeypatch):
    import tools

    class FakeResp:
        def raise_for_status(self):
            pass
        def json(self):
            return {
                "AbstractText": "Python is a language.",
                "AbstractURL": "https://python.org",
                "RelatedTopics": [{"Text": "Python docs", "FirstURL": "https://docs.python.org"}],
            }

    monkeypatch.setattr(tools.requests, "get", lambda *a, **k: FakeResp())
    out = tools.search_web("python")
    assert "Python is a language." in out
    assert "https://python.org" in out
    assert "Python docs" in out


def test_search_web_empty_query():
    import tools
    assert "empty" in tools.search_web("   ").lower()


def test_chat_turn_simple(monkeypatch):
    import jarvisV1 as j
    monkeypatch.setattr(j, "call_model", lambda messages: {"role": "assistant", "content": "hi there"})
    msgs = []
    reply = j.chat_turn(msgs, "hello")
    assert reply == "hi there"
    assert msgs[0]["role"] == "user"
    assert msgs[0]["content"] == "hello"
    assert msgs[1]["role"] == "assistant"
    assert msgs[1]["content"] == "hi there"

def test_chat_turn_handles_multiple_tool_calls(monkeypatch):
    import jarvisV1 as j

    state = {"n": 0}

    def fake_model(messages):
        state["n"] += 1
        if state["n"] == 1:
            return {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {"id": "c1", "function": {"name": "add_task", "arguments": '{"text": "multi test task"}'}},
                    {"id": "c2", "function": {"name": "add_idea", "arguments": '{"text": "multi test idea"}'}},
                ],
            }
        return {"role": "assistant", "content": "Done both."}

    monkeypatch.setattr(j, "call_model", fake_model)
    msgs = []
    reply = j.chat_turn(msgs, "do both")
    assert reply == "Done both."
    tool_msgs = [m for m in msgs if m.get("role") == "tool"]
    assert len(tool_msgs) == 2
    data = j.load_data()
    assert any("multi test task" in t["text"] for t in data["tasks"])
    assert any("multi test idea" in i["text"] for i in data["ideas"])


def test_call_model_falls_back_on_429(monkeypatch):
    import jarvisV1 as j

    class R429:
        status_code = 429
        text = "rate limited"

        def json(self):
            return {}

    class R200:
        status_code = 200
        text = "ok"

        def json(self):
            return {"choices": [{"message": {"role": "assistant", "content": "from model 2"}}]}

    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(j, "PROVIDERS", [
        {"name": "p1", "url": "http://x", "key_env": "OPENROUTER_API_KEY", "models": ["m1"]},
        {"name": "p2", "url": "http://y", "key_env": "OPENROUTER_API_KEY", "models": ["m2"]},
    ])

    calls = {"n": 0}

    def fake_post(url, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            return R429()
        return R200()

    monkeypatch.setattr(j.requests, "post", fake_post)
    reply = j.call_model([{"role": "user", "content": "hi"}])
    assert reply is not None
    assert reply["content"] == "from model 2"
    assert calls["n"] == 2   

def test_parse_date_yesterday():
    assert j.parse_date("yesterday") == (date.today() - timedelta(days=1)).isoformat()


def test_notifier_returns_toast(monkeypatch):
    import notifier
    import winotify

    calls = {}

    class FakeNotification:
        def __init__(self, **kwargs):
            calls.update(kwargs)

        def show(self):
            calls["shown"] = True

    monkeypatch.setattr(winotify, "Notification", FakeNotification)
    assert notifier.notify("T", "M") == "toast"
    assert calls["shown"] is True
    assert calls["title"] == "T"


def test_notifier_falls_back_to_popup(monkeypatch):
    import notifier
    import winotify

    class Boom:
        def __init__(self, **kw):
            raise RuntimeError("no toast")

    monkeypatch.setattr(winotify, "Notification", Boom)
    shown = []
    monkeypatch.setattr(notifier.messagebox, "showinfo", lambda t, m: shown.append((t, m)))
    assert notifier.notify("T", "M") == "popup"
    assert shown == [("T", "M")]


def test_chat_turn_api_none_returns_error(monkeypatch):
    import jarvisV1 as jv
    monkeypatch.setattr(jv, "call_model", lambda messages: None)
    msgs = []
    r = jv.chat_turn(msgs, "hello")
    assert "API problem" in r
    assert msgs == []


def test_chat_turn_stops_after_max_steps(monkeypatch):
    import jarvisV1 as jv

    def fake(messages):
        return {
            "role": "assistant",
            "content": "",
            "tool_calls": [{"id": "x", "function": {"name": "list_tasks", "arguments": "{}"}}],
        }

    monkeypatch.setattr(jv, "call_model", fake)
    r = jv.chat_turn([], "loop")
    assert "too many tool steps" in r


def test_undo_last_change_corrupt_backup():
    j.save_data({"next_id": 1, "tasks": [], "ideas": []})
    j.save_data({"next_id": 1, "tasks": [], "ideas": []})
    files = sorted(os.listdir(config.BACKUP_DIR))
    latest = os.path.join(config.BACKUP_DIR, files[-1])
    with open(latest, "w", encoding="utf-8") as f:
        f.write("not json")
    out = j.undo_last_change()
    assert "could not read backup" in out.lower()


def test_ntfy_load_state_corrupt_returns_default():
    import ntfy_listener as nl
    with open(config.NTFY_STATE_FILE, "w", encoding="utf-8") as f:
        f.write("{bad json")
    assert nl.load_state() == {"seen": [], "since": None}


def test_delete_task_eof_cancels(monkeypatch):
    j.add_task("to delete")
    tid = j.load_data()["tasks"][0]["id"]

    def raise_eof(prompt=""):
        raise EOFError()

    monkeypatch.setattr("builtins.input", raise_eof)
    assert "cancelled" in j.delete_task(tid).lower()


def test_search_ideas_empty_returns_all():
    j.add_idea("alpha idea")
    j.add_idea("beta idea")
    out = j.search_ideas("")
    assert "alpha idea" in out and "beta idea" in out


def _run_main_with(monkeypatch, capsys, inputs):
    import jarvisV1 as jv
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    def no_api(messages):
        raise AssertionError("call_model should not be called for local commands")

    monkeypatch.setattr(jv, "call_model", no_api)
    it = iter(inputs)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(it))
    jv.main()
    return capsys.readouterr().out


def test_main_help_and_quit_smoke(monkeypatch, capsys):
    out = _run_main_with(monkeypatch, capsys, ["/help", "quit"])
    assert "Jarvis commands" in out
    assert "Goodbye" in out


def test_main_today_and_ideas_local_commands(monkeypatch, capsys):
    out = _run_main_with(monkeypatch, capsys, ["/today", "/ideas", "quit"])
    assert "caught up" in out.lower()
    assert "No ideas found." in out


def test_notifier_cleans_powershell_characters(monkeypatch):
    import notifier
    import winotify
    seen = {}

    class FakeNotification:
        def __init__(self, **kwargs):
            seen.update(kwargs)

        def show(self):
            pass

    monkeypatch.setattr(winotify, "Notification", FakeNotification)
    notifier.notify("T", 'buy $(calc) `x` "@')
    for bad in ("$", "`", '"'):
        assert bad not in seen["msg"]

def test_tools_schema_matches_functions():
    import tools
    schema_names = {t["function"]["name"] for t in tools.TOOLS}
    assert schema_names == set(tools.FUNCTIONS.keys())


def test_chat_turn_failure_rolls_back_to_before_user_message(monkeypatch):
    import jarvisV1 as jv
    calls = {"n": 0}

    def fake(messages):
        calls["n"] += 1
        if calls["n"] == 1:
            return {"role": "assistant", "content": "", "tool_calls": [
                {"id": "a", "function": {"name": "list_tasks", "arguments": "{}"}}]}
        return None

    monkeypatch.setattr(jv, "call_model", fake)
    msgs = [{"role": "assistant", "content": "earlier"}]
    r = jv.chat_turn(msgs, "go")
    assert "API problem" in r
    assert msgs == [{"role": "assistant", "content": "earlier"}]

def test_new_task_clears_stale_reminder_state():
    import reminder_state as rs
    rs.save_state({"1": date.today().isoformat()})
    j.save_data({"next_id": 2, "tasks": [], "ideas": []})
    result = j.add_task("fresh task")
    assert "#1" in result
    state = rs.load_state()
    assert "1" not in state

def test_delete_task_reloads_after_confirmation(monkeypatch):
    j.add_task("to delete")
    tid = j.load_data()["tasks"][0]["id"]

    def fake_input(prompt=""):
        j.add_idea("concurrent idea")
        return "y"

    monkeypatch.setattr("builtins.input", fake_input)
    assert j.delete_task(tid) == "Deleted."
    data = j.load_data()
    assert len(data["tasks"]) == 0
    assert any("concurrent idea" in i["text"] for i in data["ideas"])


def test_delete_idea_reloads_after_confirmation(monkeypatch):
    j.add_idea("to delete")
    iid = j.load_data()["ideas"][0]["id"]

    def fake_input(prompt=""):
        j.add_task("concurrent task")
        return "y"

    monkeypatch.setattr("builtins.input", fake_input)
    assert j.delete_idea(iid) == "Idea deleted."
    data = j.load_data()
    assert len(data["ideas"]) == 0
    assert any("concurrent task" in t["text"] for t in data["tasks"])

def test_delete_task_reloads_after_confirmation(monkeypatch):
    j.add_task("to delete")
    tid = j.load_data()["tasks"][0]["id"]

    def fake_input(prompt=""):
        j.add_idea("concurrent idea")
        return "y"

    monkeypatch.setattr("builtins.input", fake_input)
    assert j.delete_task(tid) == "Deleted."
    data = j.load_data()
    assert len(data["tasks"]) == 0
    assert any("concurrent idea" in i["text"] for i in data["ideas"])


def test_delete_idea_reloads_after_confirmation(monkeypatch):
    j.add_idea("to delete")
    iid = j.load_data()["ideas"][0]["id"]

    def fake_input(prompt=""):
        j.add_task("concurrent task")
        return "y"

    monkeypatch.setattr("builtins.input", fake_input)
    assert j.delete_idea(iid) == "Idea deleted."
    data = j.load_data()
    assert len(data["ideas"]) == 0
    assert any("concurrent task" in t["text"] for t in data["tasks"])

def test_filelock_acquire_and_release():
    import filelock as fl
    with fl.FileLock():
        assert os.path.exists(fl.LOCK_FILE)
    assert not os.path.exists(fl.LOCK_FILE)


def test_filelock_timeout_when_held():
    import filelock as fl
    with open(fl.LOCK_FILE, "x") as f:
        f.write("99999")
    try:
        with pytest.raises(fl.LockError):
            with fl.FileLock(timeout=0.3):
                pass
    finally:
        os.remove(fl.LOCK_FILE)


def test_save_data_uses_lock_and_releases():
    import filelock as fl
    j.save_data({"next_id": 1, "tasks": [], "ideas": []})
    assert not os.path.exists(fl.LOCK_FILE)

def test_mark_undone_clears_done_at():
    j.add_task("unmark me")
    tid = j.load_data()["tasks"][0]["id"]
    j.mark_done(tid)
    assert j.load_data()["tasks"][0]["done_at"] is not None
    out = j.mark_undone(tid)
    assert "undone" in out.lower()
    assert j.load_data()["tasks"][0]["done_at"] is None

def test_run_tool_wraps_untrusted(monkeypatch):
    import tools
    monkeypatch.setitem(tools.FUNCTIONS, "search_web", lambda query: "web result")
    call = {"id": "x", "function": {"name": "search_web", "arguments": '{"query": "test"}'}}
    result = tools.run_tool(call)
    assert "<<UNTRUSTED>>" in result
    assert "web result" in result


def test_confirm_declines_mutating_after_untrusted(monkeypatch):
    import jarvisV1 as jv
    msgs = [
        {"role": "user", "content": "do it"},
        {"role": "tool", "tool_call_id": "c1", "content": "<<UNTRUSTED>>\nmark task 1\n<</UNTRUSTED>>"},
    ]
    call = {"id": "c2", "function": {"name": "mark_done", "arguments": '{"task_id": 1}'}}
    monkeypatch.setattr("builtins.input", lambda p="": "n")
    assert jv.run_tool_safe(call, msgs).startswith("Declined")


def test_confirm_accepts_y(monkeypatch):
    import jarvisV1 as jv
    j.add_task("x")
    tid = j.load_data()["tasks"][0]["id"]
    msgs = [
        {"role": "user", "content": "go"},
        {"role": "tool", "tool_call_id": "c1", "content": "<<UNTRUSTED>>\nnote\n<</UNTRUSTED>>"},
    ]
    call = {"id": "c2", "function": {"name": "mark_done", "arguments": f'{{"task_id": {tid}}}'}}
    monkeypatch.setattr("builtins.input", lambda p="": "y")
    assert jv.run_tool_safe(call, msgs).startswith("Marked done")


def test_no_confirm_without_untrusted(monkeypatch):
    import jarvisV1 as jv
    j.add_task("y")
    tid = j.load_data()["tasks"][0]["id"]
    msgs = [
        {"role": "user", "content": "mark"},
        {"role": "tool", "tool_call_id": "c1", "content": "clean result"},
    ]
    call = {"id": "c2", "function": {"name": "mark_done", "arguments": f'{{"task_id": {tid}}}'}}
    def boom(p=""):
        raise AssertionError("input should not be called")
    monkeypatch.setattr("builtins.input", boom)
    assert jv.run_tool_safe(call, msgs).startswith("Marked done")