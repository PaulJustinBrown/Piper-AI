# Piper AI

**AI sales assistant · Interactive product tours · Demo scheduling**

This is an independent MVP inspired by Qualified’s Piper AI. It uses a fictional software company, Northline, to demonstrate how a website visitor can move from a product question to a personalized walkthrough and a demo reservation. It contains no Qualified source code or customer data.

## Try it in two minutes

Use Python 3.11 or newer. Run these commands from the repository root.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

On Windows PowerShell, use `.venv\Scripts\Activate.ps1` for the activation step.

Open [Piper AI](http://127.0.0.1:8000) or explore the [interactive API docs](http://127.0.0.1:8000/docs). No API key is needed for the local walkthrough.

1. Ask **Does Northline work with HubSpot?** The presentation moves to the CRM integration slide.
2. Ask **How much does it cost?** and then **Tell me more** to try a follow-up. Use the slide arrows to explore other topics.
3. Select **Play narration** or **Dictate** in a supported browser. Camera preview is optional and stays on your device.
4. Enter fictional contact details, choose **51–200** seats, select **CRM sync** and reserve a time.
5. Open **View sample sales handoff**. The summary identifies the Enterprise team and includes the topics explored. The draft email reflects the selected time in UTC.

## What works

| Capability | Implementation |
| --- | --- |
| Conversation | Keyword retrieval from product facts, with optional model-generated answers and a four-question context window |
| Presentation | Five predefined slides reordered by buyer question or selected interest |
| Voice | Browser speech recognition for dictation and speech synthesis for narration |
| Qualification | Team size and product interest determine the assigned sales group |
| Scheduling | Two weekday slots per day over the next seven days, displayed in the visitor’s time zone |
| Handoff | SQLite stores consent, contact details, selected topics, reservation, summary and follow-up draft |

Security questions selected as the demo focus go to Solutions. Other leads with 51 or more seats go to Enterprise. Smaller teams go to Growth. A unique slot constraint prevents double booking.

## Architecture

```mermaid
flowchart TD
  A[Browser] --> B[FastAPI]
  B --> C[Product facts]
  C --> D[Optional language model]
  B --> E[Presentation cards]
  B --> F[Qualification and booking]
  F --> G[(SQLite)]
```

| File | Responsibility |
| --- | --- |
| `app.py` | Chat, retrieval, model fallback and static hosting |
| `sales.py` | Presentation catalog, availability, routing and reservations |
| `web/` | Responsive HTML, CSS and JavaScript interface |
| `tests/test_app.py` | Automated API and workflow tests |

## Enable model-generated answers

Set these environment variables on the server before starting the application.

| Variable | Purpose |
| --- | --- |
| `LLM_API_KEY` | Server-side API key |
| `LLM_MODEL` | A compatible chat model ID available to your account |
| `LLM_URL` | Optional trusted endpoint. Defaults to https://api.openai.com/v1/chat/completions |
| `RELAY_DB` | Optional path for the SQLite database |

Without credentials, the assistant returns matching catalog entries. With a model configured, it sends relevant product facts and up to four prior visitor questions alongside the current question. The lead form is handled separately. If the provider times out, the assistant falls back to local answers.

## Run the tests

```bash
python -m unittest discover -s tests -v
```

The tests use temporary databases and mocked model responses. They cover catalog answers, unknown questions, context, routing, validation, duplicate reservations, slide data, static files and model fallback.

## Scope and privacy

This is a local prototype. Use fictional data and keep the server bound to localhost. The camera preview does not transmit video. Browser speech services may send audio or text to an external provider. Local reservations do not create calendar invitations. CRM synchronization, outbound email, live video calls and a talking avatar are outside this build.

New chat clears the visible conversation. Saved bookings remain in the unencrypted SQLite file. Stop the server and remove `requests.sqlite3` to reset the default database. Before public deployment, add authentication, abuse prevention, data retention controls and a security review.
