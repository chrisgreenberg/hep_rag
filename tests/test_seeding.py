import random

import numpy as np
import pytest

from ragcal.seeding import seed_everything


def draw(seed: int) -> tuple[float, float, float]:
    """One number from each stream that ``seed_everything`` controls."""
    rng = seed_everything(seed)
    return (
        random.random(),
        float(np.random.random()),  # noqa: NPY002  (the legacy global state is the point)
        float(rng.random()),
    )


def test_same_seed_reproduces_every_stream() -> None:
    assert draw(1234) == draw(1234)


def test_different_seeds_give_different_numbers() -> None:
    first, second = draw(1), draw(2)

    assert all(a != b for a, b in zip(first, second, strict=True))


def test_returned_generator_is_independent_of_global_state() -> None:
    rng_a = seed_everything(5)
    expected = rng_a.random(3)

    rng_b = seed_everything(5)
    # Draws from the global streams in between must not shift the generator's numbers.
    random.random()
    np.random.random()  # noqa: NPY002

    np.testing.assert_array_equal(rng_b.random(3), expected)


@pytest.mark.parametrize("seed", [-1, 2**32])
def test_out_of_range_seed_is_rejected(seed: int) -> None:
    with pytest.raises(ValueError, match="seed must be in"):
        seed_everything(seed)
