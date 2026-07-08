# Pretty Good AI Voice Test Bot

Automated voice bot that calls the Pretty Good AI assessment line and simulates diverse orthopedic patient personas to test Pivot Point Orthopedics' AI receptionist.

## What it does

1. Places an outbound call to `+1-805-439-8008` via Twilio
2. Streams bidirectional audio over Twilio Media Streams
3. Uses OpenAI Whisper for speech-to-text and `tts-1` for patient voice
4. Uses `gpt-4o-mini` to play realistic orthopedic patient personas
5. Saves MP3 recordings and transcripts under `artifacts/`
6. Runs an evaluator agent after each call to draft bug findings

## Prerequisites

- Python 3.11+ (3.9+ may work)
- [ffmpeg](https://ffmpeg.org/) installed and available on your `PATH` (required for MP3 export)
- Twilio account with a phone number
- OpenAI API key
- [ngrok](https://ngrok.com/) or another HTTPS tunnel for local webhooks

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Fill in `.env`:

- `OPENAI_API_KEY`
- `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_PHONE_NUMBER`
- `PUBLIC_URL` — your ngrok HTTPS URL, e.g. `https://abc123.ngrok-free.app`

Start ngrok in another terminal:

```bash
ngrok http 8000
```

Copy the HTTPS forwarding URL into `PUBLIC_URL`.

Validate setup (no phone call):

```bash
python scripts/validate_setup.py
```

## Run a single test call

```bash
python bot.py --scenario 1
```

This starts the local server, places the call, waits for completion, and writes:

- `artifacts/recordings/call_01.mp3`
- `artifacts/transcripts/call_01.txt`

## Run all 10 scenarios

```bash
python scripts/run_all.py
```

This runs all scenarios sequentially (30s gap between calls) and writes `artifacts/bug_report.md`.

## Scenarios

Ten orthopedic-focused personas are defined in `scenarios/call_01.yaml` through `scenarios/call_10.yaml`, including:

- International student with ankle sprain
- Elderly refill request
- Non-fluent English shoulder pain
- Urgent wrist injury
- Interrupting MRI follow-up
- Vague post-surgery follow-up
- New patient back strain
- Weekend appointment edge case
- ACL reschedule for returning patient
- Multi-question insurance/location/PT call

## Important

- **Only call** `+1-805-439-8008` for assessment submissions
- Do **not** call the demo number shown on the pgai.us/athena confirmation page
- Use one Twilio outbound number for all test calls (E.164 format in submission form)

## Project layout

```
bot.py                  # Single-scenario runner
scripts/run_all.py      # Batch runner + bug report
src/telephony/          # Twilio + Media Streams
src/agents/             # Patient + evaluator LLM agents
scenarios/              # YAML test scenarios
artifacts/              # Recordings, transcripts, bug report
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for design notes.
