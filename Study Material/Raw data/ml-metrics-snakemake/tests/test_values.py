from pathlib import Path

import pytest
import yaml

from reference import compute

EXPECTED = yaml.safe_load((Path(__file__).parent / "expected.yaml").read_text())
VALUES = compute()


def test_same_metrics():
    assert VALUES.keys() == EXPECTED.keys()


@pytest.mark.parametrize("name", EXPECTED)
def test_value(name):
    by_formula, by_sklearn = VALUES[name]
    assert by_formula == pytest.approx(EXPECTED[name], abs=5e-5)
    if by_sklearn is not None:
        assert by_formula == pytest.approx(by_sklearn, abs=1e-9)
