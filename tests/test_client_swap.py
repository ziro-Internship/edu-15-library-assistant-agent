
"""Tests for switching between library client configurations."""

import yaml

from app.client_config import load_client_config
from app.graph import build_system_prompt


def test_client_configuration_can_be_swapped(tmp_path):
    """Verify two clients load independently and produce different prompts."""

    # Load the original Hyderabad library.
    first_client = load_client_config("config/client.yaml")

    # Create a second client's configuration.
    second_config = {
        "library": {
            "name": "Bengaluru Campus Library",
            "business_type": "college_library",
            "city": "Bengaluru",
            "email": "bengaluru@example.com",
            "whatsapp": "",
            "language": "en",
            "timezone": "Asia/Kolkata",
        },
        "policies": {
            "max_loans_per_member": 6,
            "loan_period_days": 21,
            "renewal_period_days": 7,
            "fine_per_day": 3.0,
            "currency": "INR",
        },
        "operations": {
            "contact_hours": "08:00-20:00",
            "holidays": ["2027-01-01"],
        },
        "approvals": {
            "needs_approval": ["send_message", "renew_or_reserve"],
        },
    }

    second_config_path = tmp_path / "second_client.yaml"

    with second_config_path.open("w", encoding="utf-8") as file:
        yaml.safe_dump(second_config, file)

    # Load the second client using the same loader.
    second_client = load_client_config(second_config_path)

    # Verify client-specific settings.
    assert first_client["library"]["name"] == "Hyderabad Demo Library"
    assert second_client["library"]["name"] == "Bengaluru Campus Library"

    assert first_client["policies"]["fine_per_day"] == 5.0
    assert second_client["policies"]["fine_per_day"] == 3.0

    assert first_client["policies"]["loan_period_days"] == 14
    assert second_client["policies"]["loan_period_days"] == 21

    # Verify prompts use the correct client's configuration.
    first_prompt = build_system_prompt(first_client)
    second_prompt = build_system_prompt(second_client)

    assert "Hyderabad Demo Library" in first_prompt
    assert "Bengaluru Campus Library" not in first_prompt

    assert "Bengaluru Campus Library" in second_prompt
    assert "Hyderabad Demo Library" not in second_prompt

    assert "Fine per overdue day: 5.0 INR" in first_prompt
    assert "Fine per overdue day: 3.0 INR" in second_prompt

    assert "Loan period: 14 days" in first_prompt
    assert "Loan period: 21 days" in second_prompt
