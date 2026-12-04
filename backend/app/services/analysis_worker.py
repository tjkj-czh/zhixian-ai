"""Run production analysis in a process with bounded runtime and shared slots."""
import multiprocessing
import pickle
import threading
import time

import psutil
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from ..analysis_process import SharedPoolBusy, execute
from ..core.config import settings
from ..core.database import engine

# PostgreSQL transaction-scoped locks are released when an API worker disconnects.
SLOT_NAMESPACE = 0x5A584155
_stop = threading.Event()


class WorkerDeadline(TimeoutError):
    pass


def restart():
    _stop.clear()


def request_stop():
    _stop.set()


def run_worker(fn, args, kwargs):
    try:
        with engine.begin() as slot:
            slot.exec_driver_sql("SET LOCAL statement_timeout = '2000ms'")
            for index in range(settings.AUDIO_ANALYSIS_GLOBAL_CONCURRENCY):
                if slot.scalar(text("SELECT pg_try_advisory_xact_lock(:namespace, :index)"),
                               {"namespace": SLOT_NAMESPACE, "index": index}):
                    return _supervise(fn, args, kwargs)
    except SQLAlchemyError as error:
        raise SharedPoolBusy("分析资源协调服务暂不可用") from error
    raise SharedPoolBusy("全局分析资源已满，请稍后重试")


def _supervise(fn, args, kwargs):
    deadline = time.monotonic() + settings.AUDIO_ANALYSIS_HARD_TIMEOUT_SECONDS
    runner = multiprocessing.get_context("spawn")
    memory_limit = settings.AUDIO_ANALYSIS_WORKER_MEMORY_MB * 1024 ** 2
    task = pickle.dumps((fn, args, kwargs), protocol=pickle.HIGHEST_PROTOCOL)
    receiver, sender = runner.Pipe(duplex=False)
    worker = runner.Process(target=execute, args=(sender, task, memory_limit), daemon=True)
    try:
        worker.start()
        sender.close()
        child = psutil.Process(worker.pid)
        while True:
            if _stop.is_set() or time.monotonic() >= deadline:
                raise WorkerDeadline("分析任务已达到处理时限")
            try:
                if child.memory_info().rss > memory_limit:
                    raise SharedPoolBusy("分析任务已达到内存上限")
            except psutil.NoSuchProcess:
                pass
            if receiver.poll(0.05):
                try:
                    ok, result = receiver.recv()
                except EOFError as error:
                    raise SharedPoolBusy("分析进程提前退出") from error
                if not ok:
                    raise result
                return result
    finally:
        sender.close()
        receiver.close()
        if worker.pid is not None:
            if worker.is_alive():
                worker.terminate()
            worker.join(0.5)
            if worker.is_alive():
                worker.kill()
                worker.join()
            worker.close()

