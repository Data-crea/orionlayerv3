"""Work that runs beside the launcher's window — work order 457."""
import threading


class Job:
    """`fn(log)` in a thread. `lines` is what it said; `ok` once `done`:
    False when it raised or returned False."""

    def __init__(self, fn, title=""):
        self.title, self.lines = title, []
        self.done, self.ok, self.result = False, False, None
        self._thread = threading.Thread(target=self._work, args=(fn,),
                                        daemon=True)
        self._thread.start()

    def _work(self, fn):
        try:
            self.result = fn(self.log)
            self.ok = self.result is not False
        except Exception as err:        # the window must say it, not die
            self.log(str(err))
        self.done = True

    def log(self, line):
        self.lines.append(str(line))
        print(line, flush=True)

    def join(self, timeout=None):
        self._thread.join(timeout)
