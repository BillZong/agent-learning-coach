# 评估（Evaluation）

> 状态：草稿 ｜ 对应 Topic 14、Day 38（生成质量） ｜ 决策依据：ADR-0014、ADR-0040

这个项目里有两类评估，**不要混着看**：

| 类型 | 回答的问题 | 代码 | 指标 |
| ---- | ---- | ---- | ---- |
| 检索评估 | 检索排得对不对？ | `core/rag/evaluation.py` | hit@k、MRR |
| 行为评估 | 运行时行为对不对？ | `core/agent/evaluation.py` | 用例通过率 |

本文讲第二类。第一类见 [RAG 接入说明](rag.md)。

## 1. 评估对象

评估的是**机制**，不是措辞：

- 模型请求工具时，工具是否按预期被调用（名字、顺序）；
- 工具失败时，错误是否被归一化回填、运行是否继续；
- 停止原因是否符合预期（自然结束 / 步数兜底 / 原地打转 / 连续失败）；
- 最终输出是否交付。

**为什么不评估答案质量**：Phase 0 的 Agent 还没有真实业务场景；而且答案质量
评估需要判官，判官本身不确定，用它给「机制」打分等于用不确定验证不确定。
语义质量评估推迟到 Phase 2，有真实教学场景与人工标注之后再做。

## 2. 数据集构建

用例是**数据**，住在 `evals/agent.json`，**按套件分组**（Day 62 ✓✓）：

```json
{
  "version": 2,
  "suites": [
    {
      "name": "runtime",
      "cases": [
        {
          "name": "工具失败被归一化后自愈",
          "prompt": "调用 boom 工具；如果它失败，就说明情况并给出替代方案。",
          "turns": [
            { "tool": "boom", "arguments": {} },
            { "text": "工具不可用，我改用讲解的方式回答。" }
          ],
          "expected_tool_calls": [{ "name": "boom", "status": "error" }],
          "expected_output_contains": "工具不可用"
        }
      ]
    }
  ]
}
```

**为什么按套件分组** ✓✓--**不同套件要跑在不同的工具集上** ✓✓（**运行时的用例用
echo/boom** ✓✓，**检索的用例用检索工具** ✓✓），**而报告要能按类分组** ✓✓ ✓✓。

| 字段 | 含义 |
| ---- | ---- |
| `name` | 用例名，报告里用它定位 |
| `prompt` | 用户输入 |
| `turns` | 脚本化的模型响应：`text`（回答）或 `tool`（工具调用），二选一 |
| `input_tokens` / `output_tokens` | 这一步的 token 用量（默认 0）——**要断预算就得有数** |
| `expected_stop_reason` | 期望的停止原因，默认 `completed` |
| `expected_output_contains` | 期望输出包含的子串 |
| `expected_tool_calls` | 期望按顺序发生的工具调用：`name`、`arguments`（可选）、`status`（可选，默认 `success`） |
| `expected_steps` | 期望的步数（走多远） |
| `max_tokens` / `max_cost` | token 与成本的**上限**（断言用） |
| `budget_tokens` / `budget_cost` | 给运行时的**预算**（到哪儿就停） |
| `expected_outcome` | 期望的**环境结果**（当前支持 `memories`） |
| `max_steps` | 本次运行的步数上限 |

**三层断言** ✓✓：

- **结果层** ✓✓--**停止原因** ✓✓、**最终输出** ✓✓；
- **轨迹层** ✓✓--**调了哪些工具、用了什么参数、走了几步** ✓✓、**token 与成本
  的上限** ✓✓；
- **环境层** ✓✓--**「模型说记住了」不等于「真的记住了」** ✓✓--**要看世界最后
  长什么样** ✓✓ ✓✓。

**`max_tokens` 与 `budget_tokens` 是两件事** ✓✓--**一个是「不许超过」** ✓✓，
**一个是「到这儿就停」** ✓✓ ✓✓。

**为什么用脚本化模型**：行为断言需要确定性。脚本化响应让「模型做了什么」变成
输入的一部分——用例失败时，失败原因只可能来自运行时，不来自模型的随机性。
这也意味着数据集可以进 CI，不消耗额度、不需要凭证。

**脚本驱动的工具**：数据集自带最小工具集 `build_eval_tools(world)`（`echo` 成功、
`boom` 故意失败、`remember` **写进世界** ✓✓），因此用例不依赖网络、文件或任何
外部环境 ✓✓。**检索套件用真的检索工具** ✓✓--**哈希嵌入 + 内存向量库** ✓✓，
**照样离线且确定** ✓✓ ✓✓。

## 3. 指标体系

Behavior 层的指标只有三个，都是**覆盖**而不是**质量**：

1. **通过率**：`EvalReport.summary()`。
2. **停止原因覆盖**：数据集必须包含 `completed` 之外的路径——`max_steps`、
   `repeated_call`、`consecutive_errors`。
3. **失败路径覆盖**：未知工具（`missing_tool`）、工具抛异常（`boom`）。

`tests/test_evaluation.py::test_suite_covers_failure_paths` 把第 2、3 条钉住：
**一个只覆盖成功路径的数据集，全绿也说明不了什么。**

## 4. 回归与门禁

三层，从快到慢：

| 层 | 命令 | 用途 |
| ---- | ---- | ---- |
| 单元测试 | `uv run pytest tests/test_observability.py tests/test_evaluation.py` | 机制本身的正确性 |
| 评估套件 | `make eval`（`uv run python examples/reliability_report.py`） | 数据集全量回归；不通过时非零退出，CI 已接入 |
| 全量检查 | `make check`（ruff format + ruff check + mypy + pytest + eval） | 提交前门禁 |
| **与 CI 完全一致** | **`make ci`**（= CI 工作流那套命令：再加覆盖率门槛与构建） | **推送前跑这个** |
| 覆盖率门槛 | `pytest --cov-fail-under=90`（当前 96%） | CI 必过 |

**本地跑的命令必须和 CI 跑的一致**——这条是被现实教会的：CI 的 `ruff format --check .`
覆盖整个仓库（含 Markdown 里的 Python 代码块），而本地只跑了 `src/ tests/ examples/`，
于是 CI 连着四次红灯没人发现。**`make ci` 就是为了消灭这个缝隙**。

### 4.1 静态检查的门禁范围

| 工具 | 范围 | 为什么是这个范围 |
| ---- | ---- | ---- |
| `ruff format --check .` | **整个仓库**（含 Markdown 里的 Python 代码块） | 代码块是文档的一部分，写错了就是文档错了 |
| `ruff check .` | 整个仓库 | 同上 |
| `mypy` | `src/` + `tests/` + `examples/` | 测试与示例是**行为与用法的说明书**——类型错了，说明用法错了 |
| `pytest --cov-fail-under=90` | 覆盖率 | 没有下限，覆盖率就只是个数字 |

**ruff 规则集与豁免**：规则扩到 `E/F/I/B/UP/C4/SIM/RET/PIE/PERF/FURB/LOG/G/RUF/PL/
S/TID/DTZ`，每条豁免都在 `pyproject.toml` 里写了理由——最重要的两条：

- **`RUF001/002/003`（易混淆字符）豁免**：中文标点（：，。）会命中几千条；
- **`evals/corpus` 整个目录不进 ruff**：它是**评估数据**。让 ruff 重排它会悄悄改掉
  已发布的评估数字（切分边界变了 → 嵌入变了 → 指标变了），而没人会注意到语料被
  格式化过。

**mypy 配了 pydantic 插件**：否则 `Tool(inputSchema=...)` 这类按别名构造的调用会被
误报成「未知关键字参数」。

**只读参数用 `Sequence` 而不是 `list`**：`list` 不变，`list[Message]` 传给收
`Sequence[ContentItem]` 的参数会报错——但函数明明只读。放宽签名是**API 质量**，
不是绕过检查。

加一条用例：往 `evals/agent.json` 的某个套件的 `cases` 里加一项，跑一次评估套件。
不需要改代码——这是「用例是数据」的意义。

**套件要跑在对的工具集上** ✓✓--**检索的用例要真的去查语料** ✓✓，
**所以每个套件有自己的环境** ✓✓ ✓✓。

**失败报告要能定位**：`EvalResult.failures` 逐条给出「期望 vs 实际」，例如:

```
工具调用：期望 ['另一个工具']，实际 ['echo']
```

而不是只给一个 `assert False`。

## 5. 与 Trace 的关系

评估跑完的每一次运行都会产出一条 `RunTrace`，因此用例失败时可以直接看：

```python
result.trace.steps  # 每步的 think_ms、token、工具调用
result.trace.stop_reason  # 实际停在哪
```

脚本耗尽等用例错误不会产出 Trace（`trace=None`）——运行根本没开始，没有轨迹
可言。

## 6. 生成质量评估（Phase 3 · Day 38）

**练习生成的质量评估测的是「拦截规则」，不是「模型质量」** ✓✓：把**固定的模型
输出**喂进去，验证每一道闸确实拦得住 ✓✓。

### 6.1 三层

| 层 | 拦什么 | 例子 |
| -- | ------ | ---- |
| **结构层** ✓ | 模型没按格式回答 ✓ | 题面太短、缺字段 ✓ |
| **领域层** ✓ | 格式对但业务不成立 ✓ | 难度与要求不符、理由条数对不上、类型与字段矛盾 ✓ |
| **质量闸** ✓ | 格式对、业务也成立，**但这道题废了** ✓✓ | **题面泄露答案** ✓、**选项重复** ✓、**出题理由太短** ✓ |

**质量闸是 Day 38 新增的一层** ✓✓——前两层是 Day 21 的诊断题生成留下的 ✓✓；
第三层拦的是「**能判，但这道题没有诊断价值**」的题 ✓✓。

### 6.2 数据集

`tests/data/practice_exercise_cases.json` ✓✓——每条用例是一次固定的模型输出 +
期望结果（通过 / 拒绝 + 拒绝理由里应出现的关键词 ✓✓）。

**写成数据而不是写死在代码里** ✓✓：加一条校验、删一条校验，都在这个文件里看得
见 ✓✓（改规则时能立刻看出影响了哪些用例 ✓）。

### 6.3 「正确答案总是最长的」拦不住

这是**语料级**的统计现象 ✓✓——单题看不出来 ✓✓；要拦它得先有一批题 ✓✓
（Phase 3 的评估集 ✓）。

## 7. 已知限制

| 限制 | 说明 |
| ---- | ---- |
| 不评估语义质量 | 回答讲不讲得清楚，这套机制答不上来 |
| 脚本化模型不是真实模型 | 验证的是「给定这些响应，运行时行为对不对」，不是「真实模型会不会这样响应」 |
| 真实模型的回归需要抽样 | 接真实模型后要允许一定容差（例如通过率区间），不能要求 100% 复现 |
| 数据集不随包发布 | `evals/` 属于仓库资产，不打包进 wheel |
| 生成质量评估只测拦截规则 | **模型质量不在这里测** ✓——「这道题好不好」要人来判（Day 40 / 63 ✓） |
| 干扰项质量只有「不重复」一道闸 | 「像不像学习者真会犯的错」要模型判官或人工 ✓ |
| 单题看不出「正确答案总是最长的」 | 语料级现象，要靠一批题统计 ✓ |

## 相关文档

- 可观测性：[可靠性（Reliability）](reliability.md)
- 检索评估：[RAG 接入说明](rag.md)
- 决策依据：[ADR-0014](../architecture/decisions/0014-observability-and-evaluation.md)、[ADR-0040](../architecture/decisions/0040-exercise-generation.md)
- 学习笔记：[Topic 14 · 可靠性与阶段验收](../learning/topics/14-reliability-and-phase-acceptance.md)、[Topic 38 · Exercise Generation](../learning/topics/38-exercise-generation.md)
