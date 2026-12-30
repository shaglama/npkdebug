"""Turns for what the gates run side by side.

Each gate has many small jobs and would start as many at once as there are processors. scripts/verify_all.sh runs all
gates together and names a folder in TURNS. Then a job waits here until one of its places is free, and there are as many
as processors. A job's time limit begins when it has its turn. Without TURNS, nobody waits.
"""
import contextlib
import fcntl
import os
import pathlib
import random
import time


@contextlib.contextmanager
def turn():
    folder = os.environ.get("TURNS")
    if not folder:
        yield
        return
    count = len(os.sched_getaffinity(0))
    pathlib.Path(folder).mkdir(parents=True, exist_ok=True)
    first = random.randrange(count)
    while True:
        for i in range(count):
            place = open(pathlib.Path(folder, str((first + i) % count)), "w")
            try:
                fcntl.flock(place, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                place.close()
                continue
            # The lock isn't handed on: Python closes the file in each program that the job starts
            try:
                yield
            finally:
                place.close()
            return
        time.sleep(0.02)
