"""A job process with all its children, ended together.

Windows: the child starts suspended inside a Job Object that kills its members when
its last handle closes, so even a hard-killed agent takes the whole tree with it
(pattern of backend/app/lab/engines/process.py; the agent cannot import backend).
POSIX: the child leads a new process group, killed on stop, on SIGTERM/SIGINT (see
`__main__`) and at exit. A SIGKILLed agent on POSIX leaves the group running.
"""

import atexit
import os
import signal
import subprocess
import sys
from collections.abc import Sequence

STOP_GRACE_S = 5.0


def _popen(
    argv: Sequence[str], env: dict[str, str], **platform: object
) -> subprocess.Popen[str]:
    return subprocess.Popen(  # type: ignore[call-overload, no-any-return]  # platform kwargs
        list(argv),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        **platform,
    )


if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _ntdll = ctypes.WinDLL("ntdll")
    _CREATE_SUSPENDED = 0x00000004
    _CREATE_NO_WINDOW = 0x08000000
    _EXTENDED_LIMIT_INFORMATION = 9  # JOBOBJECTINFOCLASS
    _KILL_ON_JOB_CLOSE = 0x00002000
    # PROCESS_TERMINATE | PROCESS_SET_QUOTA | PROCESS_SUSPEND_RESUME
    _PROCESS_ACCESS = 0x0001 | 0x0100 | 0x0800

    class _BasicLimit(ctypes.Structure):
        _fields_ = (
            ("PerProcessUserTimeLimit", wintypes.LARGE_INTEGER),
            ("PerJobUserTimeLimit", wintypes.LARGE_INTEGER),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        )

    class _ExtendedLimit(ctypes.Structure):
        _fields_ = (
            ("BasicLimitInformation", _BasicLimit),
            ("IoInfo", ctypes.c_ulonglong * 6),  # IO_COUNTERS, unused
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        )

    _kernel32.CreateJobObjectW.argtypes = (wintypes.LPVOID, wintypes.LPCWSTR)
    _kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    _kernel32.SetInformationJobObject.argtypes = (
        wintypes.HANDLE,
        ctypes.c_int,
        wintypes.LPVOID,
        wintypes.DWORD,
    )
    _kernel32.SetInformationJobObject.restype = wintypes.BOOL
    _kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    _kernel32.OpenProcess.restype = wintypes.HANDLE
    _kernel32.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
    _kernel32.AssignProcessToJobObject.restype = wintypes.BOOL
    _kernel32.TerminateJobObject.argtypes = (wintypes.HANDLE, wintypes.UINT)
    _kernel32.TerminateJobObject.restype = wintypes.BOOL
    _kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    _kernel32.CloseHandle.restype = wintypes.BOOL
    _ntdll.NtResumeProcess.argtypes = (wintypes.HANDLE,)
    _ntdll.NtResumeProcess.restype = wintypes.LONG

    def _check(ok: object) -> None:
        if not ok:
            raise ctypes.WinError(ctypes.get_last_error())

    def _kill_on_close_job() -> int:
        job: int | None = _kernel32.CreateJobObjectW(None, None)
        _check(job)
        assert job is not None  # checked above
        info = _ExtendedLimit()
        info.BasicLimitInformation.LimitFlags = _KILL_ON_JOB_CLOSE
        size = ctypes.sizeof(info)
        try:
            _check(
                _kernel32.SetInformationJobObject(
                    job, _EXTENDED_LIMIT_INFORMATION, ctypes.byref(info), size
                )
            )
        except OSError:
            _kernel32.CloseHandle(job)
            raise
        return job

    def _assign_and_resume(job: int, pid: int) -> None:
        handle = _kernel32.OpenProcess(_PROCESS_ACCESS, False, pid)
        _check(handle)
        try:
            _check(_kernel32.AssignProcessToJobObject(job, handle))
            if _ntdll.NtResumeProcess(handle) != 0:
                raise OSError("cannot resume the job process")
        finally:
            _kernel32.CloseHandle(handle)

    def _close_job(job: int) -> None:
        _kernel32.TerminateJobObject(job, 1)
        _kernel32.CloseHandle(job)

    def _spawn_in_job(
        argv: Sequence[str], env: dict[str, str]
    ) -> tuple[subprocess.Popen[str], int]:
        job = _kill_on_close_job()
        try:
            # Suspended until it is in the job, so no grandchild can start outside.
            process = _popen(
                argv, env, creationflags=_CREATE_SUSPENDED | _CREATE_NO_WINDOW
            )
        except BaseException:
            _close_job(job)
            raise
        try:
            _assign_and_resume(job, process.pid)
        except BaseException:
            process.kill()
            process.wait(STOP_GRACE_S)
            _close_job(job)
            raise
        return process, job

else:

    def _killpg(pid: int, sig: signal.Signals) -> None:
        try:
            os.killpg(pid, sig)
        except (ProcessLookupError, PermissionError):
            pass  # group gone (macOS answers EPERM for a group of zombies)


# Children still running, so atexit can end them; the agent runs one job at a time.
_LIVE: set["Child"] = set()


class Child:
    """A job process with its children; `stop()` ends all of them."""

    _job: int | None = None

    def __init__(self, argv: Sequence[str], env: dict[str, str]) -> None:
        if sys.platform == "win32":
            self.process, self._job = _spawn_in_job(argv, env)
        else:
            self.process = _popen(argv, env, start_new_session=True)
        _LIVE.add(self)

    def stop(self) -> None:
        """Idempotent; also reaches children whose parent already exited."""
        try:
            if sys.platform == "win32":
                if self._job is not None:
                    _close_job(self._job)
                    self._job = None
            else:
                _killpg(self.process.pid, signal.SIGTERM)
            try:
                self.process.wait(STOP_GRACE_S)
            except subprocess.TimeoutExpired:
                if sys.platform != "win32":
                    _killpg(self.process.pid, signal.SIGKILL)
                self.process.kill()
                self.process.wait(STOP_GRACE_S)
            if sys.platform != "win32":
                _killpg(self.process.pid, signal.SIGKILL)  # outliving grandchildren
        finally:
            _LIVE.discard(self)


def stop_all() -> None:
    """End every job tree still running."""
    for child in list(_LIVE):
        child.stop()


atexit.register(stop_all)
