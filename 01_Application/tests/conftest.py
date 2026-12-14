import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.hedging import build_context  # noqa: E402
from models.strategy import CaseInputs  # noqa: E402


@pytest.fixture()
def inp() -> CaseInputs:
    return CaseInputs()


@pytest.fixture()
def ctx(inp):
    return build_context(inp)
