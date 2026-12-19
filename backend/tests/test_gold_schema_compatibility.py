"""Text representation may differ between Pandas versions, not logical schema."""
import json
from hashlib import sha256

import pandas as pd
import pytest

from app.core.exceptions import DataValidationError
from app.lakehouse.gold_schema import describe, verify


def contract(fields):
    payload = {"version": "1.0.0", "fields": fields}
    return {**payload, "sha256": sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()}


def test_inferred_text_contract_reads_object_strings():
    frame = pd.DataFrame({"symbol": pd.Series(["AAPL", None], dtype=object), "close": [100., 101.]})
    schema = contract({"symbol": "str", "close": "float64"})
    verify(frame, schema)
    assert schema["fields"]["symbol"] == "str"
    verify(frame, describe(frame))


@pytest.mark.parametrize("values", [[123, 456], ["AAPL", 123], [None, None]])
def test_object_columns_are_not_blindly_accepted_as_text(values):
    frame = pd.DataFrame({"symbol": pd.Series(values, dtype=object)})
    with pytest.raises(DataValidationError):
        verify(frame, contract({"symbol": "str"}))


def test_text_compatibility_does_not_hide_tampering_or_numeric_changes():
    frame = pd.DataFrame({"symbol": pd.Series(["AAPL"], dtype=object), "close": [100.]})
    schema = contract({"symbol": "str", "close": "float64"})
    for broken in [dict(schema, sha256="invalid"), contract({"symbol": "str", "close": "int64"}),
                   contract({"symbol": "str"})]:
        with pytest.raises(DataValidationError):
            verify(frame, broken)
