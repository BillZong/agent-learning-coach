# 文档入口

这是 `docs/` 的唯一入口。不知道先读哪一篇，就看下面 §1；想知道某个说法还成不成立，看 §4 的现查命令。

## 1. 先读哪一篇

三篇，按顺序：

1. [`technical-summary.md`](technical-summary.md)——这个系统是什么、怎么搭的、踩过什么坑、还欠什么。
2. [`architecture/architecture.md`](architecture/architecture.md)——四层怎么分、依赖朝哪边、每层装什么不装什么。
3. [`engineering/domain.md`](engineering/domain.md)——学习领域的规则逐条（§4 是按天追加的接入说明）。

读完这三篇，其余都是查的：某个决定为什么这么选去 ADR，某条规则怎么落地去 `engineering/`，某个阶段收口时怎么判的去 `product/`。

**要接着上一轮干活**：先读 [`product/current-work.md`](product/current-work.md)——上一轮报告、这一轮计划、别回到哪条老路都在那一页。

## 2. 你想知道什么 → 去哪篇

| 想知道 | 去哪 |
| --- | --- |
| 这个系统是什么、怎么搭的、还欠什么 | [`technical-summary.md`](technical-summary.md) |
| 分层、依赖方向、每层装什么不装什么 | [`architecture/architecture.md`](architecture/architecture.md) |
| 某个决定为什么这么选 | [`architecture/decisions/README.md`](architecture/decisions/README.md) |
| 哪些端点要凭证、哪些有意留开 | [`architecture/api-protection.md`](architecture/api-protection.md)（**表与代码靠测试对账** ✓✓） |
| 学习领域的规则逐条 | [`engineering/domain.md`](engineering/domain.md) |
| HTTP 接口怎么用、错误体长什么样 | [`engineering/api.md`](engineering/api.md) |
| 安全边界与威胁 | [`engineering/threat-model.md`](engineering/threat-model.md)、[`engineering/security.md`](engineering/security.md)、[`product/security-review.md`](product/security-review.md) |
| Agent 运行时 / 工具 / 模型 / 检索 / 记忆 / 会话 / 沙箱 / 计划与反思 / 可靠性 / 评估 / MCP | `engineering/` 下对应篇：[`runtime.md`](engineering/runtime.md) [`tools.md`](engineering/tools.md) [`llm.md`](engineering/llm.md) [`rag.md`](engineering/rag.md) [`memory.md`](engineering/memory.md) [`session.md`](engineering/session.md) [`sandbox.md`](engineering/sandbox.md) [`planning.md`](engineering/planning.md) [`reliability.md`](engineering/reliability.md) [`evaluation.md`](engineering/evaluation.md) [`mcp.md`](engineering/mcp.md) |
| 产品需求与范围 | [`product/prd.md`](product/prd.md)、[`product/product-scope.md`](product/product-scope.md)、[`product/mvp.md`](product/mvp.md) |
| 阶段规划与里程碑 | [`product/roadmap.md`](product/roadmap.md) |
| 每个阶段收口的结论 | [`phase-0`](product/phase-0-acceptance.md) [`phase-1`](product/phase-1-acceptance.md) [`phase-2`](product/phase-2-acceptance.md) [`phase-3`](product/phase-3-acceptance.md) [`phase-4`](product/phase-4-acceptance.md) [`phase-5`](product/phase-5-acceptance.md)（六份验收报告） |
| 每周复盘 | [`week-7`](product/week-7-review.md) [`week-8`](product/week-8-review.md) [`week-9`](product/week-9-review.md) [`week-10`](product/week-10-review.md) [`week-11`](product/week-11-review.md)（五份） |
| 还欠着什么 | [`product/backlog-priority.md`](product/backlog-priority.md)、[`product/open-issues.md`](product/open-issues.md) |
| 效果与可靠性怎么量的 | [`product/agent-evaluation-report.md`](product/agent-evaluation-report.md)、[`product/learning-evaluation-report.md`](product/learning-evaluation-report.md)、[`product/assessment-evaluation-report.md`](product/assessment-evaluation-report.md)、[`product/reliability-report.md`](product/reliability-report.md) |
| 评审记录 | [`product/ai-tutor-review.md`](product/ai-tutor-review.md)、[`product/rag-engineering-review.md`](product/rag-engineering-review.md) |
| 怎么演示 | [`product/demo-guide.md`](product/demo-guide.md) |
| 界面要怎么改（第一期已定案） | [`product/ui-plan.md`](product/ui-plan.md) |
| 上一轮做到哪、这一轮做什么 | [`product/current-work.md`](product/current-work.md) |
| 每天的问题与笔记 | [`learning/topics/README.md`](learning/topics/README.md) |
| 每天的实际投入与卡点 | [`learning/daily/README.md`](learning/daily/README.md)（**记录不入库**，见 §3） |
| 四篇知识输出 | [`articles/`](articles/)（运行时、可靠性、记忆与检索、评估与可观测性） |

## 3. 目录地图

| 目录 | 是什么 | 什么时候看 |
| --- | --- | --- |
| `architecture/` | 架构主线 [`architecture.md`](architecture/architecture.md) + 端点保护范围 [`api-protection.md`](architecture/api-protection.md) + `decisions/`（每条决定一个文件，索引在 [`decisions/README.md`](architecture/decisions/README.md)） | 想知道「为什么这么定」的时候 |
| `engineering/` | 15 篇接入说明，按子系统分 | 想动手改某一层的时候 |
| `product/` | 产品文档、阶段验收、每周复盘、评估与可靠性报告，外加 [`ui-plan.md`](product/ui-plan.md)、[`current-work.md`](product/current-work.md) | 想知道「做到哪一步、欠什么」的时候 |
| `learning/topics/` | 主题笔记，一天一篇，模板统一（索引在 [`README.md`](learning/topics/README.md)） | 想看某一天想清楚了什么 |
| `learning/daily/` | 每日记录——**`*.md` 被 `.gitignore` 忽略，只有 [`README.md`](learning/daily/README.md) 入库** | 在写它的那台机器上 |
| `learning/references/` | 外部资料摘录（目前只有 `.gitkeep`） | 还没有内容 |
| `articles/` | 四篇知识输出：[`agent-runtime.md`](articles/agent-runtime.md) [`reliable-agent-system.md`](articles/reliable-agent-system.md) [`memory-and-rag.md`](articles/memory-and-rag.md) [`agent-evaluation.md`](articles/agent-evaluation.md) | 想看能带走的结论 |
| [`technical-summary.md`](technical-summary.md) | 技术总结，跨四棵子树，所以放在 `docs/` 根 | 第一篇读它 |

## 4. 数字怎么现查

**数字的值只写在 [`technical-summary.md`](technical-summary.md)，现查命令只写这一处**——同一个事实不放两处（ADR-0015）。

| 数字 | 现查命令 |
| --- | --- |
| 源文件数 | `find src -name '*.py' \| wc -l` |
| 测试文件数 | `find tests -name '*.py' \| wc -l` |
| 领域层模块数 | `ls src/agent_learning_coach/core/learning/*.py \| grep -vc __init__` |
| 用例数 | `uv run --frozen --group dev pytest -q` 末行的 `N passed`（**本地含 `docs/learning/daily/*.md` 与 `.pytest_cache/README.md`，CI 只算入库的 Markdown**） |
| 覆盖率 | `make test-cov` 末行的 `TOTAL … N%` |
| ADR 数 | `ls docs/architecture/decisions/0*.md \| wc -l`（索引行数必须与它相等） |
| 主题笔记数 | `ls docs/learning/topics/*.md \| grep -vc README.md`（索引行数必须与它相等） |
| 每日记录数（本地） | `ls docs/learning/daily/day-*.md \| wc -l` |
| HTTP 端点数 | `uv run --frozen python -c "from fastapi.routing import APIRoute; from agent_learning_coach.api.app import create_app; app=create_app(); rs=[r for x in app.routes for r in (x.original_router.routes if hasattr(x,'original_router') else [x])]; print(len({(m,r.path) for r in rs if isinstance(r,APIRoute) for m in r.methods if m not in ('HEAD','OPTIONS')}))"` → **40** |
| router 数 | `grep -cE '^[a-z_]+_router = APIRouter' src/agent_learning_coach/api/routers.py` |
| CI 作业 | `sed -n '/^jobs:/,$p' .github/workflows/ci.yml \| grep -cE '^  [a-z-]+:'` |
| Agent 评估套件数 | `python3 -c "import json;print(len(json.load(open('evals/agent.json'))['suites']))"` |
| 迁移版本数 | `ls migrations/*.sql \| wc -l`（**版本表里记的版本数必须与它相等** ✓✓） |

**HTTP 端点数与 [`architecture/api-protection.md`](architecture/api-protection.md) 的行数必须相等** ✓✓--**两者都是「端点清单」** ✗✗--**不相等就说明有一边漏了** ✗✗--**`tests/test_api_protection.py` 会对账** ✓✓ ✓✓。

## 5. 已知的坏味道

三条都是 2026-12-07 核对过的，**本轮不修**：

- [`learning/topics/01-agent-definition-boundaries.md`](learning/topics/01-agent-definition-boundaries.md) 还是「状态：未开始」的模板——Day 1 的笔记没写；
- 文档里的锚点不查——[`tests/test_docs_links.py`](../tests/test_docs_links.py) 只查链接指向的文件存在（锚点规则太琐碎，查了会天天误报）；
- 每日记录不入库——换台机器看不到「每天做了什么」。上一轮报告的入库版本在 [`product/current-work.md`](product/current-work.md)。
