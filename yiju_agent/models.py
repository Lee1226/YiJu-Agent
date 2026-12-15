from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


Modality = Literal["text", "image", "mixed"]


@dataclass
class GradeBand:
    letter: str
    min_score: int
    max_score: int
    description: str

    def contains(self, score: int) -> bool:
        return self.min_score <= score <= self.max_score


@dataclass
class Rubric:
    id: str
    scene: str
    domain: str
    checkpoint: str
    modality: Modality
    grades: list[GradeBand]
    must_preserve: list[str] = field(default_factory=list)
    hard_fail_signals: list[str] = field(default_factory=list)

    def band(self, letter: str) -> GradeBand:
        for grade in self.grades:
            if grade.letter.upper() == letter.upper():
                return grade
        known = ", ".join(g.letter for g in self.grades)
        raise KeyError(f"未知档位 {letter}，规则只有: {known}")


@dataclass
class AssistantOutput:
    type: Modality
    text: str = ""
    image_url: str = ""
    image_note: str = ""

    @property
    def is_blank(self) -> bool:
        return not (self.text.strip() or self.image_url.strip() or self.image_note.strip())


@dataclass
class ScoreCase:
    """One observed assistant turn.

    source is the user's original material (draft, question, photo description).
    user_instruction is what they asked the assistant to do.
    """

    rubric_id: str
    user_instruction: str
    source: str
    output: AssistantOutput
    scene: str = ""
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass
class ScoreResult:
    rubric_id: str
    scene: str
    grade: str | None
    score: int | None
    summary: str
    evidence: list[str]
    defects: list[str]
    status: Literal["scored", "needs_vision", "invalid_model_output"]
    raw_model: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "rubric_id": self.rubric_id,
            "scene": self.scene,
            "grade": self.grade,
            "score": self.score,
            "summary": self.summary,
            "evidence": self.evidence,
            "defects": self.defects,
            "status": self.status,
        }
