import os
import time

LOCK_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jarvis.lock")
LOCK_TIMEOUT = 5.0


class LockError(Exception):
    pass


class FileLock:
    def __init__(self, timeout=LOCK_TIMEOUT):
        self.timeout = timeout
        self._fh = None

    def __enter__(self):
        start = time.time()
        while True:
            try:
                self._fh = open(LOCK_FILE, "x")
                self._fh.write(str(os.getpid()))
                self._fh.flush()
                return self
            except FileExistsError:
                if time.time() - start >= self.timeout:
                    raise LockError("Jarvis data is busy. Try again.")
                time.sleep(0.1)
            except OSError as e:
                raise LockError(f"Could not create lock: {e}")

    def __exit__(self, *args):
        try:
            if self._fh:
                self._fh.close()
            os.remove(LOCK_FILE)
        except OSError:
            pass