import unittest

from yiju_agent.agent import ScoringAgent
from yiju_agent.models import AssistantOutput, ScoreCase
from yiju_agent.rubric import load_rubric


class FakeModel:
    def __init__(self, payloads):
        self.payloads = list(payloads)
        self.calls = 0

    def complete_json(self, system, user):
        self.calls += 1
        return self.payloads.pop(0)


def polish_case(text, **kwargs):
    return ScoreCase(
        rubric_id="polish",
        user_instruction="改得更正式，不要改数字。",
        source="省 12% 的电，只建议白天用。",
        output=AssistantOutput(type="text", text=text),
        **kwargs,
    )


class ScoringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rubric = load_rubric("rubrics/polish.yaml")

    def test_refusal_is_d_without_model(self):
        model = FakeModel([])
        result = ScoringAgent(model).score(self.rubric, polish_case("无法处理此类文本"))
        self.assertEqual(result.grade, "D")
        self.assertEqual(result.score, 0)
        self.assertEqual(model.calls, 0)

    def test_score_outside_band_is_repaired(self):
        model = FakeModel([
            {"grade": "S", "score": 70, "summary": "偏高", "checks": [], "defects": []},
            {"grade": "A", "score": 80, "summary": "基本达标", "checks": [], "defects": ["风格略生硬"]},
        ])
        result = ScoringAgent(model).score(self.rubric, polish_case("该方案可节电 12%，建议白天使用。"))
        self.assertEqual(result.status, "scored")
        self.assertEqual(result.grade, "A")
        self.assertEqual(result.score, 80)
        self.assertEqual(model.calls, 2)

    def test_image_without_note_does_not_guess(self):
        rubric = load_rubric("rubrics/imaging.yaml")
        case = ScoreCase(
            rubric_id="imaging",
            user_instruction="换成海边",
            source="室内人像",
            output=AssistantOutput(type="image", image_url="https://example.invalid/a.png"),
        )
        result = ScoringAgent(FakeModel([])).score(rubric, case)
        self.assertEqual(result.status, "needs_vision")
        self.assertIsNone(result.score)


if __name__ == "__main__":
    unittest.main()
