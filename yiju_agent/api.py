from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from yiju_agent.agent import ScoringAgent
from yiju_agent.llm import ChatClient
from yiju_agent.models import AssistantOutput, ScoreCase
from yiju_agent.rubric import load_rubric_dir

app = FastAPI(title="YiJu scoring", version="0.1.0")
RUBRIC_DIR = Path("rubrics")


class OutputBody(BaseModel):
    type: str = "text"
    text: str = ""
    image_url: str = ""
    image_note: str = ""


class ScoreBody(BaseModel):
    rubric_id: str = Field(description="rubrics 目录里的规则 id，例如 polish")
    user_instruction: str
    source: str = ""
    assistant_output: OutputBody
    config: str = "config.yaml"


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/rubrics")
def rubrics() -> dict:
    found = load_rubric_dir(RUBRIC_DIR)
    return {
        "rubrics": [
            {"id": item.id, "scene": item.scene, "domain": item.domain, "modality": item.modality}
            for item in found.values()
        ]
    }


@app.post("/score")
def score(body: ScoreBody) -> dict:
    found = load_rubric_dir(RUBRIC_DIR)
    rubric = found.get(body.rubric_id)
    if rubric is None:
        raise HTTPException(status_code=404, detail=f"没有规则 {body.rubric_id}")
    case = ScoreCase(
        rubric_id=rubric.id,
        scene=rubric.scene,
        user_instruction=body.user_instruction,
        source=body.source,
        output=AssistantOutput(
            type=body.assistant_output.type,  # type: ignore[arg-type]
            text=body.assistant_output.text,
            image_url=body.assistant_output.image_url,
            image_note=body.assistant_output.image_note,
        ),
    )
    try:
        result = ScoringAgent(ChatClient(config_path=body.config)).score(rubric, case)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=400, detail=f"找不到配置文件: {exc}") from exc
    payload = result.to_dict()
    if result.status != "scored":
        payload["http_note"] = result.status
    return payload
