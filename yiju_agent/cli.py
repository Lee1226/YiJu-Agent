from __future__ import annotations

import argparse
import json
from pathlib import Path

from yiju_agent.agent import ScoringAgent
from yiju_agent.llm import ChatClient
from yiju_agent.models import AssistantOutput, ScoreCase
from yiju_agent.rubric import load_rubric


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="按评分规则给助手回复打分")
    parser.add_argument("--rubric", required=True, help="规则 YAML 路径")
    parser.add_argument("--case", required=True, help="待评样本 JSON 路径")
    parser.add_argument("--config", default="config.yaml", help="模型配置，默认 config.yaml")
    parser.add_argument("--out", default="", help="可选，把结果写入该文件")
    args = parser.parse_args(argv)

    rubric = load_rubric(args.rubric)
    raw = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = raw.get("assistant_output") or {}
    case = ScoreCase(
        rubric_id=str(raw.get("rubric_id") or rubric.id),
        scene=str(raw.get("scene") or rubric.scene),
        user_instruction=str(raw.get("user_instruction") or ""),
        source=str(raw.get("source") or ""),
        output=AssistantOutput(
            type=output.get("type") or "text",
            text=str(output.get("text") or ""),
            image_url=str(output.get("image_url") or ""),
            image_note=str(output.get("image_note") or ""),
        ),
        meta=dict(raw.get("meta") or {}),
    )
    result = ScoringAgent(ChatClient(config_path=args.config)).score(rubric, case)
    text = json.dumps(result.to_dict(), ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if result.status == "scored" else 2
