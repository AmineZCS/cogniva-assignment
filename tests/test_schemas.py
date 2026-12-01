import json
from pathlib import Path

import pytest

from app.schemas import ExtractedInvoice

EXPECTED = json.loads((Path(__file__).parent.parent / "samples" / "expected.json").read_text())


@pytest.mark.parametrize("entry", EXPECTED, ids=lambda e: e["file"])
def test_expected_parses(entry):
    ExtractedInvoice.model_validate(entry)
