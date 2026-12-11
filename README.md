# AI 学习教练（Agent Learning Coach）

> 从零构建一个能闭环的 AI 学习教练：**目标 → 诊断 → 计划 → 学习 → 练习 → 评估 →
> 适应**。
>
> **不依赖 LangChain 之类的编排框架** ✓✓--**Agent Loop、工具系统、上下文装配、
> 记忆、检索、评估都是自己写的** ✗✗ ✓✓。

[![CI](https://github.com/BillZong/agent-learning-coach/actions/workflows/ci.yml/badge.svg)](https://github.com/BillZong/agent-learning-coach/actions/workflows/ci.yml)

---

## 它是什么

**一个学习闭环的完整实现** ✓✓--**不是问答机器人** ✗✗：

| 能力 | 在哪 |
| ---- | ---- |
| **学习领域模型** ✓✓ | `src/agent_learning_coach/core/learning/` ✓✓（目标 / 进度 / 诊断 / 计划 / 掌握度 / 薄弱点 / 复习 ✓✓） |
| **Agent Runtime** ✓✓ | `core/agent/` ✓✓（ReAct Loop、停止策略、预算、可观测性 ✓✓） |
| **工具系统** ✓✓ | `core/tools/` ✓✓（注册表、调度器、权限、参数校验 ✓✓） |
| **记忆与检索** ✓✓ | `core/memory/`、`core/rag/` ✓✓（长短期记忆、切分、嵌入、引用 ✓✓） |
| **HTTP API** ✓✓ | `api/` ✓✓（资源表见 [API 文档](docs/engineering/api.md) ✓✓） |
| **Web 界面** ✓✓ | `ui/` ✓✓（目标 / 诊断 / 计划 / 进度 / 交互 / 看板 ✓✓） |
| **评估** ✓✓ | `core/agent/evaluation.py`、`core/learning/metrics.py` ✓✓ |

**核心立场** ✓✓（都写成了 ADR ✓✓）：**领域层不依赖框架** ✓✓、**只存事实不存派生
值** ✓✓、**规则不靠没有实证的阈值** ✓✓、**「不知道」是一等状态** ✓✓ ✓✓。

---

## 快速开始

### 一条命令跑完整学习流程（离线、确定）

```bash
uv run python examples/learning_journey.py          # 脚本化模型，确定
uv run python examples/learning_journey.py --live   # 真实模型（需要 .env 凭证）
```

八步：导入材料 → 建立学习状态 → 检索（带引用）→ 装配上下文 → 直接教学 → 引用校验
→ 苏格拉底追问 → 兜底话术 ✓✓。

### 起一个能点的界面

```bash
make install-dev
uv run python -m uvicorn "agent_learning_coach.api.app:create_app" --factory --port 8000
```

打开 <http://127.0.0.1:8000> ✓✓--**根路径直接跳到界面** ✓✓ ✓✓。
**默认走 mock 模型** ✓✓--**演示不需要凭证** ✓✓ ✓✓。

### 用 Docker

```bash
docker compose up -d       # 起 API + PostgreSQL 18（数据存在数据库里）
make docker-check          # 在真实容器里验一遍：起得来、发得出、数据活得过重启
```

**数据存在 PostgreSQL 里** ✓✓--**容器重启、镜像重建，学习者的数据还在** ✓✓
（**迁移在数据库首次启动时自动跑** ✓✓）✓✓。

**不传连接串就是内存仓储** ✓✓--**演示不必装数据库** ✓✓ ✓✓。

**要跑多个 worker 就给一把共享的票据密钥** ✓✓--**`AGLC_TICKET_SECRET`**
✓✓（**事件流的票是无状态签名票** ✓✓--**没有共享密钥，worker 之间就互不认票**
✗✗--**`/health` 会说清现在是「共享」还是「每个进程自己一把」** ✓✓，ADR-0096 ✓✓）
✓✓。**不传就是每个进程随机一把** ✓✓--**单进程够用** ✓✓ ✓✓。

**换密钥时把旧的一把也留着** ✓✓--**`AGLC_TICKET_SECRET_PREVIOUS`** ✓✓（**只验不签**
✓✓）--**再给它一个死期** ✓✓（**`AGLC_TICKET_SECRET_PREVIOUS_EXPIRES_AT`**，**绝对时刻**
✓✓）--**死期之前旧密钥照样认** ✓✓--**在途的票不会因为换密钥而作废** ✓✓；**死期一到它
自己就死了** ✓✓--**重启也复活不了** ✓✓✓✓（ADR-0097 / ADR-0098 ✓✓）✓✓。

---

## 质量门禁

| 命令 | 作用 |
| ---- | ---- |
| `make fmt` / `make fmt-check` | ruff format（写入 / 只检查） |
| `make lint` | ruff check |
| `make typecheck` | mypy |
| `make test` / `make test-cov` | pytest（覆盖率门槛 90%） |
| `make eval` | **评估套件**（行为验收，失败非零退出） |
| `make check` | 提交前的全量检查 |
| `make ci` | **与 CI 一致**（推送前跑这个） |
| `make docker-check` | **在真实容器里验部署**（要 Docker） |

**本地跑的命令必须和 CI 跑的一致** ✓✓--**这条是被现实教会的** ✓✓：CI 的
`ruff format --check .` 覆盖整个仓库（**包括 Markdown 里的 Python 代码块** ✓✓），
而本地只跑了 `src/ tests/ examples/`，于是 CI 连着四次红灯没人发现 ✓✓ ✓✓。

**示例是项目最好的文档** ✓✓--**每个示例都被 CI 冒烟测试跑一遍** ✓✓
（`tests/test_examples.py` ✓✓）--**示例坏了，CI 就红** ✓✓ ✓✓。

### 界面的真浏览器测试（可选）

```bash
make install-browser   # 装依赖组 + 下 Chromium
make test-browser      # 真浏览器里点一遍六个页面
```

**默认不装浏览器** ✓✓--**没装就跳过** ✓✓--**CI 里必须真跑** ✗✗--**它设了
``AGLC_REQUIRE_BROWSER=1``** ✗✗--**缺浏览器就红，不能跳** ✗✗ ✓✓（ADR-0076 ✓✓）
✓✓。

---

## 文档

| 文档 | 讲什么 |
| ---- | ------ |
| [**文档入口**](docs/README.md) ✓✓ | **不知道先读哪一篇就看它** ✓✓--**路由表 + 目录地图 + 数字怎么现查** ✓✓ |
| [**技术总结**](docs/technical-summary.md) ✓✓ | **先读这一篇** ✓✓--**这个系统是什么、怎么搭的、踩过什么坑、还欠什么** ✓✓ |
| [`docs/architecture/architecture.md`](docs/architecture/architecture.md) | **架构** ✓✓--分层、依赖方向、边界 ✓✓ |
| [`docs/engineering/threat-model.md`](docs/engineering/threat-model.md) | **威胁模型** ✓✓--T1–T17 逐条、资产、信任边界、攻击路径 ✓✓ |
| [`docs/architecture/decisions/`](docs/architecture/decisions/README.md) | **每个决定一条 ADR** ✓✓--为什么这么选 ✓✓ |
| [`docs/engineering/`](docs/engineering/) | **工程文档** ✓✓--评估、存储、检索、学习领域 ✓✓ |
| [`docs/product/`](docs/product/) | **产品文档** ✓✓--路线图、PRD、评审报告、**欠账优先级** ✓✓ |
| [`docs/learning/`](docs/learning/) | **每天一个问题、一份笔记** ✓✓--资料、实践、反思 ✓✓ |
| [`docs/articles/`](docs/articles/) | **四篇知识输出** ✓✓--运行时、可靠性、记忆与检索、评估与可观测性 ✓✓ |

**评审报告** ✓✓：[Agent 评估](docs/product/agent-evaluation-report.md) ✓✓、
[学习评估](docs/product/learning-evaluation-report.md) ✓✓、
[可靠性](docs/product/reliability-report.md) ✓✓、
[安全评审](docs/product/security-review.md) ✓✓ ✓✓。

---

## 已知边界

**这个系统还没有** ✗✗：

- **真实学习效果证据** ✗✗--**评估都在合成数据上** ✗✗（**见学习评估报告 §5** ✓✓）✓✓；
- **多角色** ✗✗--**认证与登录有了** ✓✓（**Day 67 与 Day 73 ✓✓**），**但学习者是
  唯一的角色** ✗✗--**没有教师与管理员** ✗✗ ✓✓；
- **分布式可靠性** ✗✗--**没有租约、没有断点续跑、没有告警阈值** ✗✗ ✓✓；
- **生产环境的运维还没有** ✗✗--**镜像起得来、数据活得过重启** ✓✓（**Day 80 ✓✓**，
  **CI 在 Linux 上验** ✓✓），**但没有备份、没有监控、没有告警** ✗✗ ✗✗ ✓✓。

**它们都写在台账上** ✓✓--**不是疏漏，是还没做** ✗✗ ✓✓。
