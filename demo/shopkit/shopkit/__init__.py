"""shopkit -- a small e-commerce library used as a demo subject for rtso."""

import os
import time


def simulated_latency(seconds: float) -> None:
    """Stand-in for slow I/O (database, network) in integration tests.

    Set SHOPKIT_LATENCY_SCALE=0 to disable (used by the mutation study so that
    thousands of test runs stay fast; recorded execution times are unaffected).
    """
    scale = float(os.environ.get("SHOPKIT_LATENCY_SCALE", "1"))

    if scale > 0:
        time.sleep(seconds * scale)
