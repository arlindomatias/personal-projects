import pytest


@pytest.fixture(autouse=True)
def _isolate_shared_prices(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATA", raising=False)
