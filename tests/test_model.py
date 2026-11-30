import pytest

from rtso.model import CoverageTable, SetCoverInstance, bits, harmonic


def test_bits_and_harmonic():
    assert list(bits(0b101001)) == [0, 3, 5]
    assert harmonic(0) == 0 and harmonic(1) == 1 and abs(harmonic(3) - 11 / 6) < 1e-12


def table():
    return CoverageTable.from_mapping(
        {"t1": {"f", "g"}, "t2": {"g", "h"}, "t3": {"x"}, "t4": set()},
        {"t1": 1.0, "t2": 2.0, "t3": 0.5, "t4": 9.0},
    )


def test_restrict_reports_uncoverable_and_keeps_order():
    inst = table().restrict(["g", "h", "nope"])
    assert inst.element_names == ("g", "h")
    assert inst.uncoverable == ("nope",)
    assert inst.test_names == ("t1", "t2", "t3", "t4")
    assert inst.masks == (0b01, 0b11, 0, 0)
    assert inst.is_cover([1]) and not inst.is_cover([0])
    assert inst.frequency() == 2 and inst.max_set_size() == 2


def test_restrict_empty_change():
    inst = table().restrict([])
    assert inst.k == 0 and inst.is_cover([])


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(tests=("a", "a"), costs=(1.0, 1.0), coverage=(frozenset(), frozenset())),
        dict(tests=("a",), costs=(-1.0,), coverage=(frozenset(),)),
        dict(tests=("a",), costs=(float("nan"),), coverage=(frozenset(),)),
        dict(tests=("a",), costs=(), coverage=(frozenset(),)),
    ],
)
def test_table_validation(kwargs):
    with pytest.raises(ValueError):
        CoverageTable(**kwargs)


def test_missing_time():
    with pytest.raises(ValueError):
        CoverageTable.from_mapping({"a": {"f"}}, {})


def test_instance_requires_feasibility():
    with pytest.raises(ValueError):
        SetCoverInstance(costs=(1.0,), masks=(0b01,), n_elements=2)


def test_subinstance():
    inst = SetCoverInstance.from_sets([{0, 1}, {1, 2}, {2}], [1, 2, 3])
    sub, mp = inst.subinstance([1, 2], [2, 1])
    assert sub.masks == (0b11, 0b01) and mp == [1, 2] and sub.costs == (2.0, 3.0)
