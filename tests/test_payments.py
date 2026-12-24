from app.tools.payments import process_payment


def test_process_payment_success():
    result = process_payment("MEM001", 50.0)

    assert result["success"] is True
    assert result["member_id"] == "MEM001"
    assert result["amount"] == 50.0
    assert result["currency"] == "INR"
    assert result["status"] == "paid"


def test_payment_missing_member():
    result = process_payment("", 50.0)

    assert result["success"] is False
    assert result["error"] == "Member ID is required."


def test_payment_zero_amount():
    result = process_payment("MEM001", 0)

    assert result["success"] is False


def test_payment_negative_amount():
    result = process_payment("MEM001", -10)

    assert result["success"] is False


def test_payment_transaction_id():
    result = process_payment("MEM001", 100)

    assert result["transaction_id"].startswith("TXN-MEM001-")


def test_payment_rejects_nan():
    result = process_payment("MEM001", float("nan"))
    assert result["success"] is False


def test_payment_rejects_infinity():
    result = process_payment("MEM001", float("inf"))
    assert result["success"] is False


def test_payment_rejects_boolean_amount():
    result = process_payment("MEM001", True)
    assert result["success"] is False


def test_payment_rejects_amount_rounding_to_zero():
    result = process_payment("MEM001", 0.001)
    assert result["success"] is False


def test_payment_rejects_extremely_large_integer():
    result = process_payment("MEM001", 10**10000)

    assert result["success"] is False
    assert "finite number" in result["error"]