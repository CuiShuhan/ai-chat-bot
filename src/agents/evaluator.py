from __future__ import annotations

import json
from pathlib import Path

from openai import OpenAI

from src.config import Settings
from src.scenario import Scenario

CLINIC_NAME = "Pivot Point Orthopedics"


class EvaluatorAgent:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = OpenAI(api_key=settings.openai_api_key)

    def evaluate(self, scenario: Scenario, transcript: str) -> list[dict]:
        prompt = f"""You are a QA engineer reviewing a phone call between a patient and the AI receptionist at {CLINIC_NAME} (orthopedic clinic).

Scenario goal:
{scenario.goal}

Success criteria:
{scenario.success_criteria}

Transcript:
{transcript}

Find bugs or quality issues in the AI receptionist's responses. Focus on:
- Incorrect scheduling (e.g., booking on weekends when closed)
- Wrong medical scope (non-orthopedic issues handled incorrectly)
- Failure to clarify vague patient requests
- Poor handling of urgent cases
- Insurance or policy errors
- Unnatural or confusing conversation flow

Return JSON only with this shape:
{{
  "bugs": [
    {{
      "severity": "High|Medium|Low",
      "summary": "short title",
      "details": "what happened and why it is a problem",
      "timestamp": "MM:SS or Unknown"
    }}
  ]
}}

If no bugs found, return {{"bugs": []}}.
"""

        response = self._client.chat.completions.create(
            model=self._settings.openai_model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            response_format={"type": "json_object"},
        )
        payload = json.loads(response.choices[0].message.content)
        bugs = payload.get("bugs", [])
        for bug in bugs:
            bug["call_id"] = scenario.call_id
        return bugs

    def write_bug_report(
        self,
        all_bugs: list[dict],
        output_path: Path,
    ) -> None:
        lines = ["# Bug Report\n"]
        if not all_bugs:
            lines.append("No bugs identified across evaluated calls.\n")
        else:
            for idx, bug in enumerate(all_bugs, start=1):
                lines.extend(
                    [
                        f"## Bug {idx}: {bug.get('summary', 'Untitled')}\n",
                        f"- **Severity:** {bug.get('severity', 'Unknown')}",
                        f"- **Call:** {bug.get('call_id', 'unknown')}",
                        f"- **Timestamp:** {bug.get('timestamp', 'Unknown')}",
                        f"- **Details:** {bug.get('details', '')}\n",
                    ]
                )
        output_path.write_text("\n".join(lines), encoding="utf-8")
