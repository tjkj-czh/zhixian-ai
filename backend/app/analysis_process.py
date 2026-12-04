"""Bootstrap an analysis subprocess before importing analysis dependencies."""
import os
import pickle


class SharedPoolBusy(RuntimeError):
    pass


def execute(pipe, task, memory_limit):
    with pipe:
        try:
            limit_process_memory(memory_limit)
        except (OSError, ValueError, ImportError):
            pipe.send((False, SharedPoolBusy("无法初始化分析进程内存上限")))
            return
        # Configure native thread stacks before importing NumPy via the task.
        os.environ["OPENBLAS_NUM_THREADS"] = "1"
        os.environ["OMP_NUM_THREADS"] = "1"
        try:
            fn, args, kwargs = pickle.loads(task)
            pipe.send((True, fn(*args, **kwargs)))
        except MemoryError:
            pipe.send((False, SharedPoolBusy("分析任务已达到内存上限")))
        except Exception as error:
            pipe.send((False, error))


def limit_process_memory(limit_bytes: int) -> None:
    if os.name == "nt":
        _limit_windows_process_memory(limit_bytes)
        return

    import resource

    _, inherited_limit = resource.getrlimit(resource.RLIMIT_AS)
    if inherited_limit != resource.RLIM_INFINITY:
        limit_bytes = min(limit_bytes, inherited_limit)
    resource.setrlimit(resource.RLIMIT_AS, (limit_bytes, limit_bytes))


def _limit_windows_process_memory(limit_bytes: int) -> None:
    import ctypes as ct
    from ctypes import wintypes as wt

    class BasicLimits(ct.Structure):
        _fields_ = [
            ("per_process_user_time", ct.c_longlong),
            ("per_job_user_time", ct.c_longlong),
            ("flags", wt.DWORD),
            ("minimum_working_set", ct.c_size_t),
            ("maximum_working_set", ct.c_size_t),
            ("active_process_limit", wt.DWORD),
            ("affinity", ct.c_size_t),
            ("priority_class", wt.DWORD),
            ("scheduling_class", wt.DWORD),
        ]

    class ExtendedLimits(ct.Structure):
        _fields_ = [
            ("basic", BasicLimits),
            ("io_counters", ct.c_ulonglong * 6),
            ("process_memory", ct.c_size_t),
            ("job_memory", ct.c_size_t),
            ("peak_process_memory", ct.c_size_t),
            ("peak_job_memory", ct.c_size_t),
        ]

    kernel = ct.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.argtypes = (ct.c_void_p, wt.LPCWSTR)
    kernel.CreateJobObjectW.restype = wt.HANDLE
    kernel.GetCurrentProcess.restype = wt.HANDLE
    kernel.SetInformationJobObject.argtypes = (wt.HANDLE, wt.INT, ct.c_void_p, wt.DWORD)
    kernel.SetInformationJobObject.restype = wt.BOOL
    kernel.AssignProcessToJobObject.argtypes = (wt.HANDLE, wt.HANDLE)
    kernel.AssignProcessToJobObject.restype = wt.BOOL
    kernel.CloseHandle.argtypes = (wt.HANDLE,)
    kernel.CloseHandle.restype = wt.BOOL

    job = kernel.CreateJobObjectW(None, None)
    if not job:
        raise ct.WinError(ct.get_last_error())
    try:
        limits = ExtendedLimits()
        limits.basic.flags = 0x100  # JOB_OBJECT_LIMIT_PROCESS_MEMORY
        limits.process_memory = limit_bytes
        if not kernel.SetInformationJobObject(job, 9, ct.byref(limits), ct.sizeof(limits)):
            raise ct.WinError(ct.get_last_error())
        if not kernel.AssignProcessToJobObject(job, kernel.GetCurrentProcess()):
            raise ct.WinError(ct.get_last_error())
    finally:
        # Closing the handle leaves the limit in force until the assigned process exits.
        kernel.CloseHandle(job)
