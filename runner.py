import json
import logging
import os
import time
from datetime import datetime

import config
from logsetup import setup_logging

HEARTBEAT_SECONDS = 60


def write_status(state):
    temp_file = config.STATUS_FILE + ".tmp"
    with open(temp_file, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
    os.replace(temp_file, config.STATUS_FILE)


def main():
    setup_logging()
    logger = logging.getLogger("jarvis")
    logger.info("runner start")
    while True:
        write_status({"last_heartbeat": datetime.now().isoformat(timespec="seconds")})
        time.sleep(HEARTBEAT_SECONDS)


if __name__ == "__main__":
    main()