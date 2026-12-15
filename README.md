# YiJu-Agent

按评分规则给助手的一次回复打分。规则是数据，场景换了就换一份 YAML，不改打分循环。

一次评分看三样东西：

- 用户指令（例如「改正式一点，别动数字」）
- 原文或题目材料
- 助手气泡里的结果（文字，或图片加画面说明）

打分模型只负责对照证据并选出档位。分数必须落在该档的 `min`/`max` 里，对不上会重试一次。空回复、乱码、明确拒绝（如「无法处理此类文本」）直接记 D，不再问模型。只有图片地址、没有画面说明时不猜测画面，返回 `needs_vision`。

## 规则

| 文件 | 场景 | 域 | 输出 |
|---|---|---|---|
| [rubrics/polish.yaml](rubrics/polish.yaml) | 文稿润色 | AI办公 | 文本 |
| [rubrics/qa.yaml](rubrics/qa.yaml) | 对话问答 | AI生活 | 文本 |
| [rubrics/study.yaml](rubrics/study.yaml) | 讲解与练习 | AI学习 | 文本 |
| [rubrics/life.yaml](rubrics/life.yaml) | 生活建议 | AI生活 | 文本 |
| [rubrics/office.yaml](rubrics/office.yaml) | 办公起草 | AI办公 | 文本 |
| [rubrics/imaging.yaml](rubrics/imaging.yaml) | 影像生成或修图 | AI影像 | 图片 |
| [rubrics/social.yaml](rubrics/social.yaml) | 社交文案 | AI社交 | 文本 |

`polish.yaml` 使用给定的润色考察点和 S/A/B/C/D 描述。其余文件是同一结构的起点，正式评测前应按真实考察点改 `checkpoint` 和各档 `description`。

## 运行

模型地址和模型名写在 [config.yaml](config.yaml)，一般不用再 export：

```yaml
base_url: http://172.27.13.54:8888/v1
model: Qwen35/Qwen3.5-397B-A17B-W4A8
```

同目录下直接跑：

```bash
pip install -r requirements.txt
python -m yiju_agent --rubric rubrics/polish.yaml --case examples/polish_case.json
```

换一份配置用 `--config other.yaml`。环境变量 `YIJU_BASE_URL`、`YIJU_MODEL`、`YIJU_API_KEY`、`YIJU_TIMEOUT`、`YIJU_ENABLE_THINKING` 若已设置，会覆盖配置文件。

样本格式见 [examples/polish_case.json](examples/polish_case.json)。影像样本要把看图记录写进 `assistant_output.image_note`，见 [examples/imaging_case.json](examples/imaging_case.json)。当前这条文本模型接口不会被当成视觉模型。

不连模型的校验：

```bash
python -m unittest tests/test_scoring.py
```
