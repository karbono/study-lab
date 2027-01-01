"""Coordinate disk usage across concurrent material imports in this process."""
import shutil
import threading

_lock = threading.Lock()
RESERVE = 256 * 1024**2


def write_chunk(stream, data):
    # Network reads stay outside this short critical section.
    with _lock:
        if shutil.disk_usage(stream.name).free < RESERVE + len(data):
            raise ValueError("Insufficient space for material")
        stream.write(data)
        stream.flush()
