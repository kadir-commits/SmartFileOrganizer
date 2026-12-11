
from queue import Queue, Empty
from threading import Lock
from pathlib import Path


class TaskManager:

    _STOP_SIGNAL = object()

    def __init__(self):
        self._queue = Queue()
        self._lock = Lock()

        self._tasks = {}
        self._active_tasks = 0
        self._completed_tasks = 0
        self._failed_tasks = 0
        self._skipped_tasks = 0
        self._shutdown = False

    @staticmethod
    def _get_task_key(task: dict) -> str:
        path = Path(task["path"]).resolve()
        return str(path).casefold()

    def add_task(self, task: dict) -> bool:
        if not isinstance(task, dict):
            raise TypeError("Task must be a dictionary.")

        if "type" not in task or "path" not in task:
            raise ValueError("Task must contain type and path.")

        task_key = self._get_task_key(task)

        with self._lock:
            if self._shutdown:
                return False

            if task_key in self._tasks:
                return False

            self._tasks[task_key] = "pending"
            self._queue.put((task_key, task))

        return True

    def get_task(self, timeout: float | None = None) -> dict | None:
        try:
            item = self._queue.get(timeout=timeout)
        except Empty:
            return None

        if item is self._STOP_SIGNAL:
            self._queue.task_done()
            return None

        task_key, task = item

        with self._lock:
            self._tasks[task_key] = "processing"
            self._active_tasks += 1

        task["_task_key"] = task_key
        return task

    def complete_task(self, task: dict, result: str = "completed") -> None:
        task_key = task.get("_task_key")

        if result not in ("completed", "failed", "skipped"):
            raise ValueError("Invalid task result.")

        with self._lock:
            if task_key not in self._tasks:
                raise ValueError("Unknown task.")

            if self._tasks[task_key] != "processing":
                raise ValueError("Task is not processing.")

            self._active_tasks -= 1

            if result == "completed":
                self._completed_tasks += 1

            elif result == "failed":
                self._failed_tasks += 1

            else:
                self._skipped_tasks += 1

            self._tasks.pop(task_key)

        self._queue.task_done()

    def wait_until_empty(self) -> None:
        self._queue.join()

    def shutdown(self) -> None:
        with self._lock:
            if self._shutdown:
                return

            self._shutdown = True
            self._queue.put(self._STOP_SIGNAL)

    def get_status(self) -> dict:
        with self._lock:
            return {
                "pending_tasks": sum(
                    status == "pending"
                    for status in self._tasks.values()
                ),
                "active_tasks": self._active_tasks,
                "completed_tasks": self._completed_tasks,
                "skipped_tasks": self._skipped_tasks,
                "failed_tasks": self._failed_tasks,
                "shutdown": self._shutdown
            }
