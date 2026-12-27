import os

import pytest

from api.ai import language_model


@pytest.mark.skipif(
    not os.getenv("LLM_URL"),
    reason="Requires an explicitly configured local inference server",
)
def test_local_generation():
    facts = [
        {
            "source": "Invoice 1 page 1",
            "text": "The new account differs from the approved one.",
        },
        {"source": "Invoice 1 page 1", "text": "The total is INR 900."},
    ]
    a = language_model("Which payment issue needs review?", facts, [])
    assert a["status"] == "available", a
    assert a["claims"] and all(claim in facts for claim in a["claims"])
