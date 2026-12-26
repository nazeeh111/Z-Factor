"""Exchange a prompt and bounded stdout with a configured POSIX command."""

from contextlib import closing, contextmanager
import errno
import os
import select
import selectors
import signal
import subprocess
import sys
import threading
import time


def has_exited(child):
    """Observe our child without collecting its status before group cleanup."""
    if hasattr(os, "waitid"):
        return os.waitid(os.P_PID, child.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None
    return _kqueue_exited(child.pid)


def _kqueue_exited(pid):
    # macOS Python before 3.13 lacks waitid. Popen.poll() would reap the
    # leader, so the group identifier could be reused before stop_group.
    event = select.kevent(pid, filter=select.KQ_FILTER_PROC, flags=select.KQ_EV_ADD,
                          fflags=select.KQ_NOTE_EXIT)
    with closing(select.kqueue()) as queue:
        try:
            # Separate registration from retrieval so registration errors
            # are raised, never mistaken for a NOTE_EXIT event.
            queue.control([event], 0, 0)
        except ProcessLookupError:
            # The child can finish before registration. We still own wait().
            return True
        return bool(queue.control([], 1, 0))


def stop_group(child):
    try:
        os.killpg(child.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except PermissionError:
        # Darwin can report EPERM when only the unreaped leader remains.
        if sys.platform != "darwin" or not has_exited(child):
            raise


def reap(child, timeout=1):
    try:
        child.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        # A kernel operation may delay exit after SIGKILL.
        pass


def wait_for_group_exit(pid):
    """A killed worker may still own a file lock after its leader is reaped."""
    deadline = time.monotonic() + 1
    while time.monotonic() < deadline:
        try:
            # Only probe after releasing the leader's PID. Never signal a
            # possibly reused group again.
            os.killpg(pid, 0)
        except ProcessLookupError:
            return
        except PermissionError:
            # Darwin can report EPERM during exit, before locks are released.
            # It is not evidence that the group no longer exists.
            pass
        time.sleep(.01)


def guard_command(owner, launch_status, argv):
    """Own the command group until its leader exits or the caller disappears."""
    wake, notify = os.pipe()
    os.set_blocking(notify, False)
    # This standalone process has one child. SIGCHLD wakes the same wait that
    # watches the owner's pipe, including when the child exits during Popen.
    signal.signal(signal.SIGCHLD, lambda signum, frame: None)
    signal.set_wakeup_fd(notify)
    try:
        with selectors.DefaultSelector() as events:
            try:
                events.register(owner, selectors.EVENT_READ)
                if events.select(0):
                    return 1
                child = subprocess.Popen(argv, start_new_session=True)
            except OSError as exc:
                os.write(launch_status, str(exc.errno or errno.EIO).encode("ascii"))
                return 1
            finally:
                os.close(launch_status)
            try:
                events.register(wake, selectors.EVENT_READ)
                signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGCHLD})
                while not has_exited(child):
                    for key, _ in events.select():
                        if key.fd == owner:
                            return 1
                        os.read(wake, 4096)
            finally:
                stop_group(child)
                reap(child)
                wait_for_group_exit(child.pid)
    finally:
        signal.set_wakeup_fd(-1)
        os.close(notify)
        os.close(wake)
        os.close(owner)
    if child.returncode is None:
        return 1
    if child.returncode < 0:
        signum = -child.returncode
        if signum not in (signal.SIGKILL, signal.SIGSTOP):
            signal.signal(signum, signal.SIG_DFL)
            signal.pthread_sigmask(signal.SIG_UNBLOCK, {signum})
        os.kill(os.getpid(), signum)
        return 128 + signum
    return child.returncode


@contextmanager
def managed_command(argv, *, cwd, env, stderr, deadline, timeout):
    owner = writer = launch_read = launch_write = None
    child = None
    # Defer the CLI's normal Ctrl-C only across Popen's handle acquisition.
    # The child keeps its normal signal mask and exec signal dispositions.
    defer = (threading.current_thread() is threading.main_thread()
             and signal.getsignal(signal.SIGINT) is signal.default_int_handler)
    interrupted = False

    def remember(signum, frame):
        nonlocal interrupted
        interrupted = True

    try:
        owner, writer = os.pipe()
        launch_read, launch_write = os.pipe()
        guardian = [sys.executable, "-I", "-S", os.path.abspath(__file__),
                    str(owner), str(launch_write), *argv]
        if defer:
            signal.signal(signal.SIGINT, remember)
        try:
            child = subprocess.Popen(guardian, cwd=cwd, env=env, stdin=subprocess.PIPE, stderr=stderr,
                                     stdout=subprocess.PIPE, start_new_session=True,
                                     pass_fds=(owner, launch_write))
        finally:
            if defer:
                signal.signal(signal.SIGINT, signal.default_int_handler)
        if interrupted:
            raise KeyboardInterrupt
        os.close(launch_write)
        launch_write = None
        # Preserve launch errors as OS errors so callers keep the same request
        # pending. This private pipe is closed before the guardian waits.
        with selectors.DefaultSelector() as startup:
            startup.register(launch_read, selectors.EVENT_READ)
            if not startup.select(max(0, deadline - time.monotonic())):
                raise subprocess.TimeoutExpired(argv, timeout)
        error = os.read(launch_read, 32)
        if error:
            code = int(error)
            raise OSError(code, os.strerror(code), argv[0])
        yield child
    finally:
        for fd in (writer, owner, launch_read, launch_write):
            if fd is not None:
                os.close(fd)
        if child is not None:
            child.stdin.close()
            child.stdout.close()
            # Allow the guardian to finish both bounded cleanup steps.
            reap(child, timeout=3)


def exchange(argv, payload, *, cwd, env, timeout, limit, stderr=None, cancel_marker=None):
    """Return None on cancellation, after closing the owner's pipe to stop the group."""
    deadline = time.monotonic() + timeout
    head = bytearray()
    received = sent = 0
    drain_deadline = None
    check_at = 0.
    if cancel_marker is not None and cancel_marker.is_file():
        return None
    with managed_command(argv, cwd=cwd, env=env, stderr=stderr, deadline=deadline, timeout=timeout) as child:
        with selectors.DefaultSelector() as streams:
            streams.register(child.stdout, selectors.EVENT_READ)
            streams.register(child.stdin, selectors.EVENT_WRITE)
            while True:
                now = time.monotonic()
                if cancel_marker is not None and now >= check_at:
                    if cancel_marker.is_file():
                        return None
                    # Bound filesystem work even when a model streams large output.
                    check_at = now + .05
                if drain_deadline is None:
                    if now >= deadline:
                        raise subprocess.TimeoutExpired(argv, timeout)
                    if has_exited(child):
                        # Flush buffered output without waiting indefinitely for
                        # EOF from a worker that inherited a pipe.
                        drain_deadline = min(deadline, now + .2)
                        if not child.stdin.closed:
                            streams.unregister(child.stdin)
                            child.stdin.close()
                if drain_deadline is not None and (not streams.get_map() or now >= drain_deadline):
                    break
                left = (drain_deadline if drain_deadline is not None else deadline) - now
                if not streams.get_map():
                    time.sleep(min(left, .01))
                    continue
                ready = streams.select(min(left, .05))
                if not ready and drain_deadline is not None:
                    break
                for key, _ in ready:
                    if key.fileobj is child.stdout:
                        chunk = os.read(key.fd, 65536)
                        if not chunk:
                            streams.unregister(child.stdout)
                        else:
                            received += len(chunk)
                            head.extend(chunk if limit is None else chunk[:max(0, limit - len(head))])
                    else:
                        try:
                            sent += os.write(key.fd, payload[sent:sent + select.PIPE_BUF])
                        except BrokenPipeError:
                            sent = len(payload)
                        if sent == len(payload):
                            streams.unregister(child.stdin)
                            child.stdin.close()
    return subprocess.CompletedProcess(argv, child.returncode), bytes(head), received


if __name__ == "__main__":
    sys.exit(guard_command(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3:]))
