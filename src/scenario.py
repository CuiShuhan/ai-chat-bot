from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from src.config import get_settings


@dataclass
class Scenario:
    id: str
    persona: str
    chief_complaint: str
    goal: str
    opening_line: str
    success_criteria: str
    patient_identity: dict[str, str] = field(default_factory=dict)
    topics_to_raise: list[str] = field(default_factory=list)
    edge_behaviors: dict[str, Any] = field(default_factory=dict)

    @property
    def call_id(self) -> str:
        return self.id


def load_scenario(scenario_num: int) -> Scenario:
    settings = get_settings()
    path = settings.scenarios_dir / f"call_{scenario_num:02d}.yaml"
    if not path.exists():
        raise FileNotFoundError(f"Scenario file not found: {path}")

    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle)

    return Scenario(
        id=data.get("id", f"call_{scenario_num:02d}"),
        persona=data["persona"],
        chief_complaint=data["chief_complaint"],
        goal=data["goal"],
        opening_line=data["opening_line"],
        success_criteria=data["success_criteria"],
        patient_identity=data.get("patient_identity", {}),
        topics_to_raise=data.get("topics_to_raise", []),
        edge_behaviors=data.get("edge_behaviors", {}),
    )


def list_scenarios() -> list[int]:
    settings = get_settings()
    nums = []
    for path in sorted(settings.scenarios_dir.glob("call_*.yaml")):
        stem = path.stem.replace("call_", "")
        if stem.isdigit():
            nums.append(int(stem))
    return nums
