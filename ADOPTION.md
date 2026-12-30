# Day 17: Client Adoption Kit

## Overview

The Library Assistant Agent supports client-specific configuration through YAML.

A new library can customize its identity, location, language, operating hours, loan policies, fine rates, currency, and approval requirements without modifying the configuration loader.

## 1. Configure a New Client

Copy `config/client.yaml` and update the settings for the new library.

| Configuration | Description |
|---|---|
| `library.name` | Library name |
| `library.business_type` | Organization type |
| `library.city` | Library location |
| `library.email` | Library contact email |
| `library.whatsapp` | WhatsApp contact |
| `library.language` | Preferred language |
| `library.timezone` | Local timezone |
| `policies.max_loans_per_member` | Configured maximum loan limit |
| `policies.loan_period_days` | Standard loan duration |
| `policies.renewal_period_days` | Renewal duration |
| `policies.fine_per_day` | Daily fine rate |
| `policies.currency` | Currency code |
| `operations.contact_hours` | Library operating hours |
| `operations.holidays` | Library holidays |
| `approvals.needs_approval` | Actions requiring human approval |

The configuration loader validates the required sections and policy values.

**Note:** The maximum-loan setting is configurable, but checkout-limit enforcement requires a checkout workflow to be implemented.

## 2. Prepare Client Data

Prepare the library's data according to `DATA_SCHEMA.md`.

Onboarding data may include:

- Member/student records.
- Book catalog CSV files.
- Book copy and availability records.
- Borrowing and renewal records.
- Fine records.

For libraries using Koha, collect the required API credentials and connection details securely. Store credentials in environment variables or `.env`, never in the YAML configuration or source code.

Validate imported records against the expected database schema before connecting the client database.

## 3. Prepare Syllabus Documents

Collect relevant syllabus PDFs and other academic documents from the client library.

These documents can be used as source material for a Retrieval-Augmented Generation (RAG) workflow when document ingestion and retrieval are configured.

The current project also contains structured syllabus-topic data. Do not assume that collecting a PDF automatically makes it searchable.

## 4. Configure Environment Variables

Set the required model provider, API keys, database settings, and communication-channel credentials in `.env`.

Example categories include:

- LLM provider API key.
- Database connection settings.
- Telegram bot token.
- Koha API credentials, when applicable.

Never commit `.env` or expose sensitive credentials.

## 5. Start the Application

Build and start the application using Docker Compose:

```bash
docker compose up --build
```

Verify that the application and its communication channels start successfully.

Run the automated tests:

```bash
pytest -q
```

## 6. Configure Communication Channels

Configure the client's preferred supported communication channel.

Currently supported project integrations include:

- Telegram.
- Web application/API.

Verify that the configured channel can communicate with the agent successfully.

## 7. Client Configuration Swap Test

The project includes two example client configurations:

### Client 1: Hyderabad Demo Library

- City: Hyderabad.
- Business type: college_library.
- Contact hours: 09:00–21:00.
- Currency: INR.

### Client 2: Bengaluru Campus Library

- City: Bengaluru.
- Business type: college_library.
- Contact hours: 08:00–20:00.
- Currency: INR.

The automated test creates a second client configuration and loads it using the same `load_client_config()` function.

Run the test:

```bash
pytest tests/test_client_swap.py -v
```

The test verifies that:

- Both client configurations load successfully.
- Client names and locations differ.
- Fine rates and loan periods can differ.
- System prompts reflect the selected client's configuration.

This verifies configuration-level client customization. Separate database isolation and fully independent production tenants must be configured and tested before production onboarding.

## 8. Production Adoption Checklist

Before onboarding a real library:

- [ ] Configure the library profile in `config/client.yaml`.
- [ ] Prepare and validate catalog and member data.
- [ ] Configure database connectivity.
- [ ] Configure Koha credentials if required.
- [ ] Collect syllabus documents for the supported document-ingestion workflow.
- [ ] Configure environment variables and secrets.
- [ ] Review fine, loan, and renewal policies.
- [ ] Review human approval requirements.
- [ ] Test communication channels.
- [ ] Verify client data isolation.
- [ ] Test the application with client-specific data.
- [ ] Run the full automated test suite.

## Conclusion

The adoption kit separates client-specific settings from the application's configuration-loading logic.

This provides a foundation for adapting the Library Assistant Agent to different libraries while keeping configuration management consistent. Production onboarding additionally requires validation of each client's data, integrations, security, and operational policies.