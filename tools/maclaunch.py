"""Run the macOS player's hidden engine on the native SDL desktop."""
from contextlib import contextmanager, nullcontext
import fcntl
import os
import signal
import subprocess
import time

import engine_start
from core import paths, ports


@contextmanager
def shutdown_signals():
    """Interrupt waits, never child creation or cleanup. Children inherit
    normal signal handling at exec; only the launcher defers its signals."""
    pending = None
    waiting = False

    def stop():
        if pending == signal.SIGINT:
            raise KeyboardInterrupt
        raise SystemExit(128 + pending)

    def request(signum, _frame):
        nonlocal pending
        if pending is None:
            pending = signum
            if waiting:
                stop()

    @contextmanager
    def interruptible():
        nonlocal waiting
        try:
            waiting = True
            if pending is not None:
                stop()
            yield
        finally:
            waiting = False

    previous = {}
    try:
        for sig in (signal.SIGHUP, signal.SIGTERM, signal.SIGINT):
            previous[sig] = signal.signal(sig, request)
        yield interruptible
        if pending is not None:
            stop()
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


def _foreign_engine(executable):
    """Refuse an existing game even if it has not opened its port yet."""
    names = {paths.engine_name(), os.path.basename(executable)}
    listing = subprocess.check_output(
        ["/bin/ps", "-Aww", "-o", "pid=", "-o", "stat=", "-o", "comm="],
        text=True, errors="replace")
    for row in listing.splitlines():
        fields = row.split(None, 2)
        if (len(fields) == 3 and not fields[1].startswith("Z")
                and os.path.basename(fields[2]) in names):
            return fields[0]
    return None


def _ready(proc, source, timeout, out):
    deadline = time.monotonic() + timeout
    partial = ""
    while proc.poll() is None and time.monotonic() < deadline:
        text = partial + source.read()
        failed = engine_start.server_failure(text)
        if failed:
            out(f"REFUSED: {failed}")
            return False
        if engine_start.READY in text:
            if proc.poll() is not None:
                break
            out(f"READY: orion2re PID {proc.pid}, log {source.name}")
            return True
        partial = text.rpartition("\n")[2]
        time.sleep(0.1)
    if proc.returncode is None:
        out(f"TIMEOUT after {timeout} s waiting for {engine_start.READY!r}")
    else:
        out(f"EXITED with {proc.returncode} before {engine_start.READY!r}")
    return False


def _stop(proc, out):
    if proc.poll() is not None:
        out(f"orion2re PID {proc.pid} had already ended")
        return
    proc.terminate()
    try:
        proc.wait(timeout=5)
        out(f"orion2re PID {proc.pid} stopped (SIGTERM)")
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
        out(f"orion2re PID {proc.pid} did not stop; SIGKILL")


@contextmanager
def engine(log_path, env, out=print, timeout=engine_start.START_DEADLINE,
           prepare=None, waiting=nullcontext):
    """Yield our direct child's PID after its own READY line, or None."""
    # Two simultaneous starts could otherwise read each other's READY from
    # the same player log before either child has bound its port.
    with open(f"{log_path}.lock", "a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            out("REFUSED: another OrionLayer player is already starting or running")
            yield None
            return
        port = ports.ext_port(env)
        if not engine_start.port_free(port):
            out(f"REFUSED: port {port} is taken")
            yield None
            return
        executable = paths.engine()
        foreign = _foreign_engine(executable)
        if foreign:
            out(f"REFUSED: orion2re PID {foreign} is already running; close it first")
            yield None
            return
        if prepare is not None:
            prepare(out)
        env.update(ORION2RE_HIDE_WINDOW="1", ORION2RE_NO_VSYNC="1")
        engine_start.apply_language(env, out)
        cmd = engine_start.command(False, executable, ("-skip-intro",))
        engine_start.keep_previous(log_path, out)
        with open(log_path, "w") as handle:
            try:
                proc = subprocess.Popen(
                    cmd, cwd=paths.game_dir(), env=env, stdin=subprocess.DEVNULL,
                    stdout=handle, stderr=subprocess.STDOUT, start_new_session=True)
            except OSError as err:
                out(f"Could not start {executable}: {err}")
                yield None
                return
        try:
            with open(log_path, encoding="utf-8", errors="replace") as source, waiting():
                ready = _ready(proc, source, timeout, out)
            yield proc.pid if ready else None
        finally:
            _stop(proc, out)
