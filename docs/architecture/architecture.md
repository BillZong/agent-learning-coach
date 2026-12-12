# 系统架构

> 版本：0.2.0
> 状态：已接受（持续维护）
> 最后更新：2026-12-07

## 1. 系统概述

Agent Learning Coach 是一个面向成年学习者的 AI 学习教练，旨在通过个性化和自适应的学习体验，帮助学习者实现学习目标。

系统围绕完整的学习闭环组织核心业务流程：

`Diagnose → Plan → Learn → Practice → Evaluate → Adapt`

即：

**诊断 → 规划 → 学习 → 练习 → 评估 → 调整**

系统将学习业务领域与 Agent 执行能力分离，以提高系统的可维护性、可测试性和技术扩展能力。

## 2. 架构设计原则

1. **领域优先（Domain First）**：学习领域的业务逻辑不依赖特定的 LLM 提供商或 Agent 框架。
2. **关注点分离（Separation of Concerns）**：业务逻辑、Agent 执行、API 和基础设施具有明确的职责边界。
3. **确定性核心（Deterministic Core）**：关键业务规则和状态流转由确定性的应用逻辑控制。
4. **技术解耦（Provider Independence）**：LLM 提供商和基础设施组件应具备可替换性。
5. **基于证据的学习（Evidence-Based Learning）**：学习进度和知识掌握度的判断应基于可观察的学习证据。
6. **可靠性优先（Reliability by Design）**：从设计初期就考虑 Agent 执行失败处理、可观测性和效果评估。

## 3. 四层：装什么、不装什么、依赖谁

系统的核心是四层。**每一层写清三件事：装什么、不装什么、依赖谁**——边界靠「不装什么」守，不靠「装什么」。

### 3.1 领域层 `core/learning`

| | |
| --- | --- |
| **装什么** | 学习领域的规则、纯函数、不可变对象：学习者与课程、目标与状态机、进度与迁移、诊断与判定、计划与版本、练习与题目、评估与证据、掌握度与薄弱点、复习记录与间隔、知识点依赖与路径、跨聚合一致性检查 |
| **不装什么** | **不 import 任何框架**、**不读时钟**、**不碰 I/O**；不发明「什么时候调」的判断；不存派生值 |
| **依赖谁** | 只依赖标准库与自身；跨聚合只按 id 引用；需要模型或运行时能力时经窄接口（`Grader` / `EffortEstimator` / `ExerciseGenerator`）或桥接（`bridge.to_goal_spec` / `bridge.to_unit_goal_spec`）单向出边界 |

要点：

- **31 个模块**（实测，命令见 [`docs/README.md`](../README.md) §4）；
- **不变量在构造时校验**——非法状态在领域层就出不来；
- **顺序与闭包是派生视图，不持久化**——`order()`（先学什么）、`prerequisite_closure()`（补课顺序）、`dependent_closure()`（影响范围）、`parent_of()` / `children_of()`（主题层级）；
- **状态由迁移历史派生**，历史是唯一事实来源；
- **「不知道」是一等状态**：没有证据就没有掌握度（不是 0）；「判不了」不折算成对或错；映射缺失走降级而不是抛异常。

决策依据：[ADR-0001](decisions/0001-init-architecture.md)、[ADR-0015](decisions/0015-learning-domain-boundaries.md)、[ADR-0016](decisions/0016-knowledge-representation.md)、[ADR-0017](decisions/0017-learning-goal-modeling.md)、[ADR-0018](decisions/0018-learning-progress.md)、[ADR-0020](decisions/0020-diagnostic-assessment.md)、[ADR-0021](decisions/0021-structured-generation.md)、[ADR-0023](decisions/0023-diagnostic-assessment.md)、[ADR-0024](decisions/0024-learning-planning.md)、[ADR-0025](decisions/0025-plan-versioning.md)、[ADR-0055](decisions/0055-review-scheduling.md)、[ADR-0083](decisions/0083-review-in-plan.md)。
接入说明：[学习领域接入说明](../engineering/domain.md)。

### 3.2 应用层 `core/application`

| | |
| --- | --- |
| **装什么** | 用例编排与判断：注册、诊断同步、计划生成、自适应、练习与提交、评估与证据回写、看板、复习、任务与确认、检索与教学、会话 |
| **不装什么** | **不发明业务规则**——规则在领域层；不直接写存储细节之外的框架代码；不读时钟 |
| **依赖谁** | `core/learning`（规则）、`core/storage`（仓储端口）、`core/llm` 与 `core/agent`（经端口与桥接）、`core/rag` 与 `core/memory` |

**领域层回答「什么是真的」，应用层回答「现在做什么」。** 四条规则：

1. **先写进度，后写计划**——计划是从进度算出来的，反过来写会写出一份「依据是假的」计划；这个顺序还让重试是幂等的；
2. **矛盾按领域模型允许的迁移处置**——诊断说不会、进度说已学会 → 保留进度并报告（领域模型没有「已学会 → 未开始」这条边）；
3. **写边界是「两次独立的聚合写」**，不是跨聚合事务；中间失败会留下半更新状态，重跑是安全的；
4. **幂等**：进度内容没变就不写；计划内容没变就不产生新版本——空版本是噪音。

决策依据：[ADR-0027](decisions/0027-application-services.md)。

### 3.3 API 层 `api/`

| | |
| --- | --- |
| **装什么** | HTTP ↔ 用例的翻译：13 个 router / 40 个端点、`/api/v1` 前缀、请求与响应形状、统一错误体、异步任务与 SSE |
| **不装什么** | **薄**——路由里没有业务判断，不校验业务不变量；不含领域模型 |
| **依赖谁** | `core/application`（用例）与 `core/storage`（装配）；**`core` 不 import `api`，也不 import FastAPI** |

| 模块 | 职责 |
| ---- | ---- |
| `api/app.py` | 把路由、错误处理与依赖装成应用 |
| `api/routers.py` | HTTP ↔ 用例的翻译——路由里没有业务判断 |
| `api/schemas.py` | 请求与响应的形状——与领域模型分开 |
| `api/errors.py` | 错误 → 统一响应体 |
| `api/dependencies.py` | 仓储与应用服务的装配 |

异步任务与 SSE：提交 / 查询 / 取消 / 事件 / 确认，事件序号从 1 连续，是断线重连的游标。

决策依据：[ADR-0060](decisions/0060-api-design.md)、[ADR-0061](decisions/0061-async-task-api.md)。
接入说明：[API 接入说明](../engineering/api.md)。

### 3.4 存储层 `core/storage`

| | |
| --- | --- |
| **装什么** | **形状**（`codecs`：领域对象 ↔ JSON 兼容负载，带 `schema_version`）、**协议**（仓储端口 + `Stored` + 乐观锁规则）、**两套实现**（进程内参考实现与 PostgreSQL 适配器，18 个仓储适配器） |
| **不装什么** | **不存派生状态**——只存历史；不把领域规则抄一遍；不订阅、不推送 |
| **依赖谁** | `core/learning`（codec 认领域对象）、`psycopg` 3（**只在存储层惰性导入**） |

要点：

- **同一批契约测试跑两套实现**——「答案必须一样」不是靠人相信，是靠同一份断言跑出来的；
- 乐观锁规则只写在 `ensure_writable` 一处，两个实现共用；SQL 侧并发建的唯一约束冲突要翻译成 `ConflictError`；
- 负载带 `schema_version`，不认识的版本明确拒绝，不半懂半猜；
- **解码时重跑领域层不变量**——只守写的一端，数据库就是可以绕过守门人的入口；
- PostgreSQL 的 schema 在 `migrations/`：聚合之间用列（外键 + 索引），聚合内部用 JSONB，CHECK 约束把两者绑死。

决策依据：[ADR-0026](decisions/0026-persistence-baseline.md)、[ADR-0071](decisions/0071-sql-adapter.md)。

### 3.5 依赖方向

```text
界面 ──► API ──► 应用层 ──► 领域层
                    │            │
                    └────────────┴──► 存储（协议 + 两套实现）

                    Agent 运行时（llm / tools / agent / rag / memory）
                         ▲
                         └── 领域层只经 bridge 单向出边界
```

**允许的边：**

- `api` → `core/application`、`core/storage`；
- `core/application` → `core/learning`、`core/storage`、`core/llm`、`core/agent`、`core/rag`、`core/memory`；
- `core/storage` → `core/learning`（**例外 1**：codec 认领域对象）；
- `core/learning` → `core/agent`（**例外 2**：只经 `bridge.to_goal_spec` / `bridge.to_unit_goal_spec` 单向，知识点 id 不越过桥接）；
- `ui` → `api`（**例外 3**：界面是 API 的真客户端，只用公开端点）。

**禁止的边：** `core/learning` → 任何框架 / 模型 / 存储；`core` → `api`；`core/storage` → `core/application`；`core/rag` → `core/agent`。

## 4. 两个卫星

### 4.1 Agent 运行时

通用 Agent 执行能力，与学习领域无关，可被别的产品复用：`core/llm`（模型抽象）、`core/tools`（工具系统）、`core/agent`（ReAct 循环与 Execution Context、计划与反思、可观测性与评估）、`core/rag`（检索）、`core/memory`（记忆）。

| 能力 | 位置 | 接入说明 |
| --- | --- | --- |
| 模型抽象（`LLMClient` Protocol、Provider 命名空间注册表、结构化输出、测试替身） | `core/llm` | [llm.md](../engineering/llm.md) |
| 工具系统（注册表、调度器、JSON Schema 校验、结果归一化、回调、MCP 双向适配） | `core/tools` | [tools.md](../engineering/tools.md)、[mcp.md](../engineering/mcp.md) |
| ReAct 循环、Execution Context、成本与预算、停止策略 | `core/agent` | [runtime.md](../engineering/runtime.md) |
| 计划与反思（`Plan` / `PlanTask` / `Reflection`、`Planner` 协议） | `core/agent/planning.py` | [planning.md](../engineering/planning.md) |
| 可观测性与评估（`RunTrace` / `compute_metrics` / `EvalHarness`） | `core/agent` | [reliability.md](../engineering/reliability.md)、[evaluation.md](../engineering/evaluation.md) |
| RAG 四段流水线（加载 → 切分 → 嵌入 → 向量存储 → 检索） | `core/rag` | [rag.md](../engineering/rag.md) |
| 记忆（会话记忆、长短期记忆） | `core/memory` | [memory.md](../engineering/memory.md) |
| 会话与 HITL、沙箱边界 | `core/agent`、`core/tools` | [session.md](../engineering/session.md)、[sandbox.md](../engineering/sandbox.md) |

**仍然成立的硬约束：**

1. **每条 `tool_call` 都有对应的 `tool_result`**——因此结果可直接作为下一轮对话输入继续；
2. **Trace 是投影，不是第二套事件系统**——事实只有一份（执行上下文的事件、步记录、工具结果）；
3. **评估断言行为，不断言措辞**——工具调用序列、失败归一化、停止原因、输出交付可精确断言；语义质量不可回归，不能当门禁；
4. **过滤必须下推到存储层**——在应用层过滤等于把全部向量拉回内存再筛；
5. **文档与切片 id 必须可复现**——由来源哈希推导，重新摄取不产生重复记录；
6. **计划是带状态与历史的对象，不是一段可被整体覆盖的文本**；**反思不改计划**——改计划是另一步，且必须引用那条反思。

### 4.2 界面层 `ui/`

**六个页面**，都是静态页 + 原生脚本，**没有构建步骤**：

| 页面 | 做什么 |
| ---- | ------ |
| `index.html` | 学习台：一屏给出当前学习者、当前目标与课程、闭环六段导轨、旅程、到期复习、刚发生了什么、知识点与薄弱点；登记学习者、建课、建目标、激活；**「旅程」常驻四步（诊断 → 计划 → 练一道 → 看评估），排好计划后前两步收成一行摘要** |
| `diagnosis.html` | 诊断：答题、提交诊断（上下文来自学习台，身份不再问第二遍）；**旅程的次级视图** |
| `plan.html` | 计划：时间线、版本历史、确认入口（上下文来自学习台，身份不再问第二遍） |
| `progress.html` | 进度：每个知识点的状态与迁移历史（上下文来自学习台，身份不再问第二遍） |
| `session.html` | 交互：会话、对话、练习、反馈（上下文来自学习台，身份不再问第二遍） |
| `dashboard.html` | 看板：先说下一步，再是知识点、薄弱点、计划与变更（上下文来自学习台，身份不再问第二遍） |

四条约束：

- **界面是 API 的真客户端**——它只用公开端点，所以它能跑通就说明接口能用；
- **答案不外泄**——练习的响应体里没有正确选项；把答案发给浏览器等于把题抄在客户端；
- **身份存在 `localStorage`**——密钥只在登记那一刻给一次，浏览器得自己留着它；
- **界面进 CI**——真浏览器点一遍六个页面，CI 里缺浏览器就红，不能跳；失败的请求（4xx/5xx）算失败，不只是 JS 报错；
- **六个旧 URL 全部保留、不重定向**——旅程是首页内的一段（练习与评估也在里面，不另开会话），诊断页、计划页与会话页降为次级视图，不是替代品。

决策依据：[ADR-0062](decisions/0062-learning-ui.md)、[ADR-0063](decisions/0063-learning-interaction.md)、[ADR-0064](decisions/0064-dashboard.md)、[ADR-0076](decisions/0076-ui-in-ci.md)、[ADR-0081](decisions/0081-review-link-and-params.md)、[ADR-0085](decisions/0085-ui-context-and-assets.md)、[ADR-0087](decisions/0087-ui-home-station.md)、[ADR-0088](decisions/0088-ui-context-bar.md)、[ADR-0089](decisions/0089-ui-journey.md)。
界面改造方案（提案）：[`docs/product/ui-plan.md`](../product/ui-plan.md)。

## 5. 核心业务流程

系统的核心业务流程是自适应学习闭环。

1. **诊断（Diagnose）**：了解学习者当前的知识水平，识别知识薄弱点。
2. **规划（Plan）**：根据学习目标和诊断结果生成个性化学习计划。
3. **学习（Learn）**：提供具有上下文的教学内容和学习材料。
4. **练习（Practice）**：生成练习任务，收集学习者的答题结果。
5. **评估（Evaluate）**：根据学习证据评估学习效果和知识掌握情况。
6. **调整（Adapt）**：更新学习者状态，并根据评估结果调整学习计划。

整个流程由应用层负责协调。

LLM 主要承担理解、推理、生成和辅助评估等概率性任务；关键业务状态变更和业务规则由确定性的领域逻辑进行管理。

## 6. 技术选型

| 技术领域 | 当前选型 | 状态 |
|---|---|---|
| 开发语言 | Python 3.13+ | 已确定 |
| 包管理 | uv | 已确定 |
| 数据校验 | Pydantic | 已确定 |
| LLM 接入 | LiteLLM + OpenAI 兼容端点 | 已确定（ADR-0002） |
| Agent 协议 | MCP | 已确定（ADR-0004） |
| 向量数据库 | PostgreSQL + pgvector | 已确定 |
| 自动化测试 | pytest | 已确定 |
| 代码检查与格式化 | Ruff | 已确定 |
| 静态类型检查 | mypy | 已确定 |
| API 框架 | FastAPI | 已确定（ADR-0060） |
| 关系型数据库 | PostgreSQL | 已确定（ADR-0071）——schema + psycopg 3 适配器 |
| 界面 | 静态页 + 原生脚本 | 已确定（ADR-0062） |
| 打包 | uv + Docker | 已确定（Day 66） |
| 可观测性 | 内置 Trace / Metrics，OpenTelemetry 待接入 | 已确定（ADR-0014） |

注：技术选型会随着工程实践持续验证和调整。依赖库已经引入，不代表对应技术方案已经成为最终架构决策。

**`chromadb` 不在依赖里** ✓✓--**文档摄取走自带的解析器** ✓✓（Day 101 更正 ✓✓）；**本项目的向量存储不基于它**——路线是 PostgreSQL + pgvector（ADR-0011）。`pymupdf`、`e2b-code-interpreter`、`tavily-python` 同样是给后续 Topic 预留的。

## 7. 现状与边界

**四层各自今天装了什么、还欠什么：**

| 层 | 今天 | 还欠 |
| --- | --- | --- |
| 领域层 | 目标 / 进度 / 诊断 / 计划 / 版本 / 练习 / 评估 / 证据 / 掌握度 / 薄弱点 / 复习 / 依赖与路径 / 一致性检查 | 掌握度与复习间隔的**参数没有实证**（先验 (1,1)、初始 1 天、倍数 2）；目标与知识点的跨课程身份待定 |
| 应用层 | 学习闭环、自适应、练习、看板、任务、检索、教学、会话、认证 | 负载迁移工具没有；没有租约与断点续跑 |
| API 层 | 13 个 router / 40 个端点、异步任务与 SSE、统一错误体、每学习者密钥 | 没有多角色（学习者是唯一角色）；Agent 轨迹没有 HTTP 端点 |
| 存储层 | 形状 + 协议 + 两套实现，同一批契约测试 | 迁移靠 `docker-entrypoint-initdb.d` 首次启动执行一次，没有版本表、没有增量迁移 |

**两条不在四层里的边界：**

- **多用户与认证**：已有每学习者一把密钥（ADR-0070、ADR-0077），但没有多角色；
- **学习效果**：所有评估都在合成数据上，**还没有真实学习者的数据**。

**这些不是疏漏，是还没做**——逐条编号见 [`product/backlog-priority.md`](../product/backlog-priority.md) 与 [`product/open-issues.md`](../product/open-issues.md)。

## 8. 相关文档

- 文档入口：`../README.md`
- 产品需求文档：`../product/prd.md`
- 产品范围：`../product/product-scope.md`
- 产品路线图：`../product/roadmap.md`
- 架构决策记录：`./decisions/README.md`
- **威胁模型**：`../engineering/threat-model.md`
- 学习领域接入说明：`../engineering/domain.md`
- 计划与反思接入说明：`../engineering/planning.md`
- 评估设计：`../engineering/evaluation.md`
- **Demo 指南**：`../product/demo-guide.md`
- **界面方案（提案）**：`../product/ui-plan.md`
- **Agent 评估报告**：`../product/agent-evaluation-report.md`
- **学习评估报告**：`../product/learning-evaluation-report.md`
- **可靠性报告**：`../product/reliability-report.md`
- **安全评审报告**：`../product/security-review.md`
