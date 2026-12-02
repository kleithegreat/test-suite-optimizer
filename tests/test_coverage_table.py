import pytest

from rtso.coverage_table import CoverageTable


def test_coverage_table():
    table = CoverageTable.from_mapping({'fast': {'f'}, 'slow': {'f', 'g'}}, {'fast': 0.1, 'slow': 1.0})
    assert table.functions == {'f', 'g'}
    assert table.total_cost == pytest.approx(1.1)


@pytest.mark.parametrize('cost', [-1, float('nan'), float('inf')])
def test_invalid_runtime(cost):
    with pytest.raises(ValueError):
        CoverageTable.from_mapping({'test': {'f'}}, {'test': cost})


def test_missing_runtime():
    with pytest.raises(ValueError, match='missing execution time'):
        CoverageTable.from_mapping({'test': {'f'}}, {})
