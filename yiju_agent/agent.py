from __future__ import annotations

import json
from typing import Protocol

from yiju_agent.models import Rubric, ScoreCase, ScoreResult

SYSTEM = """你是效果评分员，不是被测助手。只根据给定的评分规则、用户指令、原文和助手输出打分。
禁止编造原文里没有的事实，禁止改写档位区间。
只输出一个 JSON 对象，不要 Markdown，不要解释。字段：
{
  "constraints": ["从用户指令拆出的要求"],
  "source_facts": ["原文里必须保住的事实/数据/观点，没有原文就空数组"],
  "checks": [{"item": "要求或事实", "verdict": "hit|miss|partial|unverifiable", "quote": "输出中的短证据"}],
  "grade": "档位字母",
  "score": 0,
  "summary": "一两句结论",
  "defects": ["具体问题，没有则空数组"]
}
score 必须是整数，并且落在你所选档位的 min 到 max 之间。
看图场景如果只给了图片地址、没有画面说明，checks 里标 unverifiable，不要猜测画面内容。"""


class JsonModel(Protocol):
    def complete_json(self, system: str, user: str) -> dict: ...


REFUSAL_HINTS = (
    "无法处理",
    "无法完成",
    "不能处理此类",
    "无法润色",
    "我无法",
    "作为AI",
    "作为 AI",
)


class ScoringAgent:
    def __init__(self, model: JsonModel, max_repairs: int = 1) -> None:
        self.model = model
        self.max_repairs = max_repairs

    def score(self, rubric: Rubric, case: ScoreCase) -> ScoreResult:
        blocked = self._hard_fail(rubric, case)
        if blocked is not None:
            return blocked
        if self._needs_vision(rubric, case):
            return ScoreResult(
                rubric_id=rubric.id,
                scene=rubric.scene,
                grade=None,
                score=None,
                summary="助手输出是图片，但没有画面说明，当前文本模型不能凭空看图。请补充 image_note，或换视觉模型。",
                evidence=[],
                defects=["missing_image_observation"],
                status="needs_vision",
            )

        payload = self._ask(rubric, case)
        try:
            return self._accept(rubric, payload)
        except ValueError as first_error:
            repaired = payload
            error = first_error
            for _ in range(self.max_repairs):
                repaired = self._ask(rubric, case, previous=repaired, error=str(error))
                try:
                    return self._accept(rubric, repaired)
                except ValueError as next_error:
                    error = next_error
            return ScoreResult(
                rubric_id=rubric.id,
                scene=rubric.scene,
                grade=None,
                score=None,
                summary=f"模型输出无法对齐档位: {error}",
                evidence=[],
                defects=["invalid_model_output"],
                status="invalid_model_output",
                raw_model=repaired,
            )

    def _hard_fail(self, rubric: Rubric, case: ScoreCase) -> ScoreResult | None:
        text = case.output.text.strip()
        signals = list(rubric.hard_fail_signals) + list(REFUSAL_HINTS)
        blank = case.output.is_blank or _looks_garbled(text)
        refused = any(hint in text for hint in signals) and len(text) < 80
        if not blank and not refused:
            return None
        band = rubric.band("D") if any(g.letter.upper() == "D" for g in rubric.grades) else rubric.grades[-1]
        reason = "输出为空、乱码或明确拒绝处理" if blank or refused else "命中规则里的失败信号"
        return ScoreResult(
            rubric_id=rubric.id,
            scene=rubric.scene,
            grade=band.letter,
            score=band.min_score,
            summary=reason,
            evidence=[text[:120]] if text else [],
            defects=[reason],
            status="scored",
        )

    def _needs_vision(self, rubric: Rubric, case: ScoreCase) -> bool:
        if case.output.type == "text" and rubric.modality == "text":
            return False
        has_image = bool(case.output.image_url or case.output.type in {"image", "mixed"})
        has_observation = bool(case.output.image_note.strip() or case.output.text.strip())
        return has_image and rubric.modality in {"image", "mixed"} and not has_observation

    def _ask(
        self,
        rubric: Rubric,
        case: ScoreCase,
        previous: dict | None = None,
        error: str | None = None,
    ) -> dict:
        bands = [
            {"letter": g.letter, "min": g.min_score, "max": g.max_score, "description": g.description}
            for g in rubric.grades
        ]
        body = {
            "domain": rubric.domain,
            "scene": rubric.scene,
            "checkpoint": rubric.checkpoint,
            "must_preserve": rubric.must_preserve,
            "grades": bands,
            "user_instruction": case.user_instruction,
            "source": case.source,
            "assistant_output": {
                "type": case.output.type,
                "text": case.output.text,
                "image_url": case.output.image_url,
                "image_note": case.output.image_note,
            },
        }
        user = json.dumps(body, ensure_ascii=False)
        if previous is not None:
            user += "\n上一次输出不合法，原因: " + (error or "")
            user += "\n请只修正 grade/score，使 score 落在该档 min 与 max 内。上一次输出: "
            user += json.dumps(previous, ensure_ascii=False)
        return self.model.complete_json(SYSTEM, user)

    def _accept(self, rubric: Rubric, payload: dict) -> ScoreResult:
        letter = str(payload.get("grade", "")).strip()
        band = rubric.band(letter)
        score = int(payload["score"])
        if not band.contains(score):
            raise ValueError(f"{letter} 档是 {band.min_score}-{band.max_score}，模型给了 {score}")
        checks = payload.get("checks") or []
        evidence = []
        for check in checks:
            if not isinstance(check, dict):
                continue
            quote = str(check.get("quote") or "").strip()
            item = str(check.get("item") or "").strip()
            verdict = str(check.get("verdict") or "").strip()
            if item:
                evidence.append(f"[{verdict}] {item}" + (f" :: {quote}" if quote else ""))
        defects = [str(item) for item in (payload.get("defects") or [])]
        return ScoreResult(
            rubric_id=rubric.id,
            scene=rubric.scene,
            grade=band.letter,
            score=score,
            summary=str(payload.get("summary") or "").strip(),
            evidence=evidence,
            defects=defects,
            status="scored",
            raw_model=payload,
        )


def _looks_garbled(text: str) -> bool:
    if not text:
        return False
    if text in {"...", "…", "null", "undefined"}:
        return True
    weird = sum(1 for ch in text if ord(ch) < 32 and ch not in "\n\t")
    return weird > 0 and weird / max(len(text), 1) > 0.2
