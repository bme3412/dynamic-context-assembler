"""Display helpers in the API service (the rest of it needs the pipeline's data/ and is checked by running it)."""

from graphrag.service import pretty


def test_pretty_company_names():
    assert pretty("APPLIED MATERIALS INC /DE") == "Applied Materials Inc"
    assert pretty("QUALCOMM INC/DE") == "Qualcomm Inc"
    assert pretty("NVIDIA CORP") == "NVIDIA Corp"
    assert pretty("ON SEMICONDUCTOR CORP") == "ON Semiconductor Corp"
    assert pretty("Marvell Technology, Inc.") == "Marvell Technology, Inc."
