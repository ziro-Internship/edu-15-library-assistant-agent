
import pytest

from app.graph import invoke_with_retry


class TemporaryFailureModel:
    def __init__(self, failures):
        self.failures = failures
        self.attempts = 0

    def invoke(self, messages):
        self.attempts += 1

        if self.attempts <= self.failures:
            raise TimeoutError("Temporary model timeout")

        return "Successful response"


class PermanentFailureModel:
    def __init__(self):
        self.attempts = 0

    def invoke(self, messages):
        self.attempts += 1
        raise ValueError("Invalid model request")


def test_retry_succeeds_after_temporary_failure(monkeypatch):
    model = TemporaryFailureModel(failures=1)

    monkeypatch.setattr("app.graph.time.sleep", lambda _: None)

    result = invoke_with_retry(model, ["test message"])

    assert result == "Successful response"
    assert model.attempts == 2


def test_retry_stops_after_maximum_attempts(monkeypatch):
    model = TemporaryFailureModel(failures=3)

    monkeypatch.setattr("app.graph.time.sleep", lambda _: None)

    with pytest.raises(TimeoutError):
        invoke_with_retry(model, ["test message"])

    assert model.attempts == 3


def test_non_retryable_error_is_not_retried():
    model = PermanentFailureModel()

    with pytest.raises(ValueError):
        invoke_with_retry(model, ["test message"])

    assert model.attempts == 1


def test_retry_uses_exponential_delays(monkeypatch):
    model = TemporaryFailureModel(failures=2)
    delays = []

    monkeypatch.setattr(
        "app.graph.time.sleep",
        lambda delay: delays.append(delay),
    )

    result = invoke_with_retry(model, ["test message"])

    assert result == "Successful response"
    assert model.attempts == 3
    assert delays == [0.25, 0.5]



@pytest.mark.parametrize("max_attempts", [0, -1, 1.5, True])
def test_retry_rejects_invalid_max_attempts(max_attempts):
    model = TemporaryFailureModel(failures=0)

    with pytest.raises(ValueError, match="max_attempts"):
        invoke_with_retry(
            model,
            ["test message"],
            max_attempts=max_attempts,
        )

    assert model.attempts == 0


@pytest.mark.parametrize("base_delay", [-0.1, "0.25", True])
def test_retry_rejects_invalid_base_delay(base_delay):
    model = TemporaryFailureModel(failures=0)

    with pytest.raises(ValueError, match="base_delay"):
        invoke_with_retry(
            model,
            ["test message"],
            base_delay=base_delay,
        )

    assert model.attempts == 0
