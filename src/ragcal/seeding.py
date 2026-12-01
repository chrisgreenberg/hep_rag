"""Seeding for reproducible runs."""

import random

import numpy as np

MAX_SEED = 2**32  # exclusive upper bound accepted by numpy's legacy global seeding


def seed_everything(seed: int) -> np.random.Generator:
    """Seed the global RNGs and return a NumPy ``Generator`` for the caller's own use.

    Two mechanisms, for two audiences:

    * The *global* state of ``random`` and ``numpy.random`` is seeded as a safety net
      for third-party code that draws from it.
    * Our own code should not rely on global state. Take the returned ``Generator``
      and pass it explicitly to whatever needs randomness. A function that receives
      its own generator gives the same numbers no matter what ran before it; with
      shared global state, adding one unrelated random draw upstream shifts every
      number downstream (and, later, every bootstrap interval with it).

    Limits worth knowing:

    * String hashing is randomised per Python process, so iterating over a ``set`` of
      strings can come out in a different order on every run. This function cannot
      fix that from inside the process. Never let set order reach a result: sort.
    * PyTorch is not seeded here. That is added together with the dependency in
      Phase 3, where it can be tested against the real library.
    """
    if not 0 <= seed < MAX_SEED:
        raise ValueError(f"seed must be in [0, 2**32), got {seed}")
    random.seed(seed)
    np.random.seed(seed)  # noqa: NPY002  (deliberate: this is the legacy global state)
    return np.random.default_rng(seed)
