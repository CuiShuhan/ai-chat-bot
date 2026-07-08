# Architecture

This bot tests Pretty Good AI's orthopedic receptionist by placing real outbound phone calls through Twilio and simulating patient conversations with an LLM-driven caller. The design prioritizes natural turn-taking over scripted IVR flows: Twilio Media Streams send live audio to a FastAPI WebSocket handler, which buffers inbound speech using simple energy-based VAD, transcribes each utterance with OpenAI Whisper, generates the next patient reply with `gpt-4o-mini`, and streams synthesized speech back with OpenAI `tts-1` encoded as 8 kHz mu-law for Twilio.

Scenarios are defined as YAML files describing orthopedic personas, chief complaints, and test goals for Pivot Point Orthopedics. After each call, transcripts and mixed recordings are saved locally, and a second `gpt-4o-mini` pass evaluates the receptionist for scheduling mistakes, scope errors, and clarification failures. This split keeps the runtime loop lightweight while still producing structured bug reports for submission.

We chose Media Streams instead of TwiML `<Say>`/`<Gather>` because the challenge evaluates conversational quality first. A single OpenAI API key covers dialogue, STT, and TTS to keep setup simple and costs low, while Twilio remains the only telephony provider because the assessment requires real phone calls.
