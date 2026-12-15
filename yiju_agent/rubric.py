from __future__ import annotations

from pathlib import Path

import yaml

from yiju_agent.models import GradeBand, Rubric


def load_rubric(path: str | Path) -> Rubric:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"评分规则不是对象: {path}")
    grades = [
        GradeBand(
            letter=str(item["letter"]).strip(),
            min_score=int(item["min"]),
            max_score=int(item["max"]),
            description=str(item["description"]).strip(),
        )
        for item in data["grades"]
    ]
    if not grades:
        raise ValueError("评分规则至少要有一个档位")
    return Rubric(
        id=str(data["id"]).strip(),
        scene=str(data["scene"]).strip(),
        domain=str(data.get("domain", "")).strip(),
        checkpoint=str(data["checkpoint"]).strip(),
        modality=data.get("modality", "text"),
        grades=grades,
        must_preserve=list(data.get("must_preserve") or []),
        hard_fail_signals=list(data.get("hard_fail_signals") or []),
    )


def load_rubric_dir(directory: str | Path) -> dict[str, Rubric]:
    root = Path(directory)
    found: dict[str, Rubric] = {}
    for path in sorted(root.glob("*.yaml")):
        rubric = load_rubric(path)
        found[rubric.id] = rubric
    return found
