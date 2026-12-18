"""Share concurrent calls within one worker without caching completed results."""
from concurrent.futures import Future
from functools import wraps
from threading import Lock


def singleflight(func):
    lock = Lock()
    pending = {}

    @wraps(func)
    def run(*args):
        with lock:
            future = pending.get(args)
            leader = future is None
            if leader:
                future = pending[args] = Future()
        if not leader:
            return future.result()
        try:
            result = func(*args)
            future.set_result(result)
            return result
        except BaseException as exc:
            future.set_exception(exc)
            raise
        finally:
            with lock:
                del pending[args]

    return run
