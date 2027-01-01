import os

FOLDER = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(FOLDER, "jarvis_data.json")
BACKUP_FILE = DATA_FILE + ".bak"
BACKUP_DIR = os.path.join(FOLDER, "backups")
BACKUP_KEEP = 7
LOG_FILE = os.path.join(FOLDER, "jarvis.log")
STATE_FILE = os.path.join(FOLDER, "reminder_state.json")
STATUS_FILE = os.path.join(FOLDER, "runner_status.json")
NTFY_URL = "https://ntfy.sh"
NTFY_STATE_FILE = os.path.join(FOLDER, "ntfy_state.json")

MAX_STEPS = 10
MAX_HISTORY = 14
MAX_TOOL_RESULT_CHARS = 1500
MAX_RETRIES = 1
REQUEST_TIMEOUT = 20
TOTAL_TIME_CAP = 45

SHOW_USAGE = False
DEBUG = False
UNTRUSTED_OPEN = "<<UNTRUSTED>>"
UNTRUSTED_CLOSE = "<</UNTRUSTED>>"
UNTRUSTED_TOOLS = {"search_web", "search_ideas"}
MUTATING_TOOLS_NEED_CONFIRM = {"add_task", "mark_done", "mark_undone", "reschedule_task", "add_idea"}

PROVIDERS = [
        {
        "name": "groq",
        "url": "https://api.groq.com/openai/v1/chat/completions",
        "key_env": "GROQ_API_KEY",
        "models": [
            "openai/gpt-oss-20b",
            "openai/gpt-oss-120b",
        ],
    },
    {
        "name": "openrouter",
        "url": "https://openrouter.ai/api/v1/chat/completions",
        "key_env": "OPENROUTER_API_KEY",
        "models": [
            "google/gemma-4-26b-a4b-it:free",
            "recursive/flint-v1.1:free",
            "nvidia/nemotron-3-ultra-550b-a55b:free",
            "nvidia/nemotron-3.5-lightning:free",
        ],
    },

]