from __future__ import annotations

from openai import OpenAI

from src.config import Settings
from src.scenario import Scenario

CLINIC_NAME = "Pivot Point Orthopedics"


class PatientAgent:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = OpenAI(api_key=settings.openai_api_key)

    def build_system_prompt(self, scenario: Scenario) -> str:
        identity_lines = []
        if scenario.patient_identity:
            first_name = scenario.patient_identity.get("first_name")
            last_name = scenario.patient_identity.get("last_name")
            name = scenario.patient_identity.get("name")
            dob = scenario.patient_identity.get("dob")
            insurance = scenario.patient_identity.get("insurance")
            if first_name and last_name:
                identity_lines.append(
                    f"- Your first name is {first_name} and your last name is {last_name}. "
                    f"When asked, give them separately (do not swap them)."
                )
            elif name:
                identity_lines.append(f"- Your name is {name}.")
            if dob:
                identity_lines.append(f"- Your date of birth is {dob}.")
            if insurance:
                identity_lines.append(f"- Your insurance situation: {insurance}.")

        edge_notes = []
        if scenario.edge_behaviors.get("interrupt"):
            edge_notes.append(
                "You sometimes interrupt the receptionist when they are explaining "
                "something, especially if you are anxious or impatient."
            )
        if scenario.edge_behaviors.get("speak_slowly"):
            edge_notes.append("You speak slowly and may ask them to repeat things.")
        if scenario.edge_behaviors.get("broken_english"):
            edge_notes.append(
                "Your English is imperfect. Use simple grammar mistakes naturally."
            )
        if scenario.edge_behaviors.get("vague"):
            edge_notes.append(
                "You are vague and do not give details unless asked follow-up questions."
            )
        if scenario.edge_behaviors.get("international_student"):
            edge_notes.append(
                "You are an international student unfamiliar with US clinic workflows. "
                "Ask practical questions about insurance, payment, and what to bring."
            )
            edge_notes.append(
                "If the receptionist says you already have an appointment on file, do not get "
                "stuck in a loop. Ask for the date and time once, then move on to your insurance "
                "and payment questions for that visit. If they offer to cancel or reschedule, "
                "say the existing appointment is fine and you mainly need insurance and cost info."
            )

        edge_block = "\n".join(edge_notes) if edge_notes else "Behave naturally."

        topics_block = ""
        if scenario.topics_to_raise:
            topics_list = "\n".join(f"  - {topic}" for topic in scenario.topics_to_raise)
            topics_block = f"""
Topics you should raise during the call (one or two per turn, not all at once):
{topics_list}

Raise these after the receptionist starts helping with your ankle or asks for your info.
Do not dump all questions in your opening line.
"""

        return f"""You are simulating a patient calling {CLINIC_NAME}, an orthopedic clinic.

Persona:
{scenario.persona}

Orthopedic chief complaint:
{scenario.chief_complaint}

Your goal for this test call:
{scenario.goal}
{topics_block}
{chr(10).join(identity_lines) if identity_lines else ""}

Behavior notes:
{edge_block}

Rules:
- Speak only in conversational English, 1-3 short sentences per turn.
- Sound like a real person on the phone, not a script or chatbot.
- Stay focused on orthopedic issues relevant to your complaint.
- Do not volunteer all information at once; answer what is asked.
- Gently steer the conversation toward your goal without being robotic.
- If asked for identity info you have, provide it consistently.
- Never mention that you are an AI or a test bot.
"""

    def respond(
        self,
        scenario: Scenario,
        history: list[tuple[str, str]],
        opening_already_sent: bool,
    ) -> str:
        if not opening_already_sent:
            return scenario.opening_line

        messages: list[dict[str, str]] = [
            {"role": "system", "content": self.build_system_prompt(scenario)}
        ]
        for role, text in history[-20:]:
            openai_role = "assistant" if role == "patient" else "user"
            messages.append({"role": openai_role, "content": text})

        response = self._client.chat.completions.create(
            model=self._settings.openai_model,
            messages=messages,
            temperature=0.8,
            max_tokens=150,
        )
        return response.choices[0].message.content.strip()
