"""Load and validate client-specific configuration."""

from pathlib import Path

import yaml


def load_client_config(config_path="config/client.yaml"):
    """Load and validate a library client configuration."""
    path = Path(config_path)

    if not path.is_file():
        raise FileNotFoundError(
            f"Client configuration not found: {path}"
        )

    with path.open("r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    if not isinstance(config, dict):
        raise ValueError("Client configuration must be a YAML mapping.")

    required_sections = {
        "library",
        "policies",
        "operations",
        "approvals",
    }

    missing = required_sections - config.keys()
    if missing:
        raise ValueError(
            f"Missing configuration sections: {', '.join(sorted(missing))}"
        )

    required_library_fields = {
        "name",
        "business_type",
        "city",
        "email",
        "whatsapp",
        "language",
        "timezone",
    }

    required_policy_fields = {
        "max_loans_per_member",
        "loan_period_days",
        "renewal_period_days",
        "fine_per_day",
        "currency",
    }

    required_operation_fields = {
        "contact_hours",
        "holidays",
    }

    for section, required_fields in (
        ("library", required_library_fields),
        ("policies", required_policy_fields),
        ("operations", required_operation_fields),
        ("approvals", {"needs_approval"}),
    ):
        values = config[section]

        if not isinstance(values, dict):
            raise ValueError(f"'{section}' must be a mapping.")

        missing = required_fields - values.keys()
        if missing:
            raise ValueError(
                f"Missing fields in '{section}': "
                f"{', '.join(sorted(missing))}"
            )

    for field in (
        "name",
        "business_type",
        "city",
        "language",
        "timezone",
        "email",
        "currency",
    ):
        value = config["library"][field] if field != "currency" else config["policies"][field]

        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"'{field}' must be a non-empty string.")

    for field in (
        "max_loans_per_member",
        "loan_period_days",
        "renewal_period_days",
    ):
        value = config["policies"][field]

        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"'{field}' must be a positive integer.")

    fine_rate = config["policies"]["fine_per_day"]

    if (
        isinstance(fine_rate, bool)
        or not isinstance(fine_rate, (int, float))
        or fine_rate < 0
    ):
        raise ValueError("'fine_per_day' must be a non-negative number.")

    if not isinstance(config["operations"]["contact_hours"], str):
        raise ValueError("'contact_hours' must be a string.")

    if not isinstance(config["operations"]["holidays"], list):
        raise ValueError("'holidays' must be a list.")

    if not isinstance(config["approvals"]["needs_approval"], list):
        raise ValueError("'needs_approval' must be a list.")

    return config