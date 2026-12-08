# 项目路线图（Roadmap）

> 项目名称：agent-learning-coach  
> 产品定位：AI Learning Coach  
> 当前版本：V1.0  
> 项目周期：12 周  
> 状态：Draft

## 1. 项目愿景（Project Vision）

构建一个具备生产级工程能力的 AI Learning Coach，通过 Agent Engineering 技术管理学习者的完整学习过程，帮助成年学习者实现持续、个性化和自适应的知识学习。

项目围绕两个核心方向持续演进：

1. **Agent Engineering：** 构建可靠、可观测、可评估、具备安全约束的 Agent Runtime。
2. **AI Learning Coach：** 构建能够理解学习者状态、组织知识、制定学习计划、提供教学与评估，并动态调整学习路径的 AI 学习教练。

核心学习闭环：

**Diagnose → Plan → Learn → Practice → Evaluate → Adapt**

核心工程原则：

- LLM 负责理解、生成、分析和概率性判断。
- 确定性工程逻辑负责业务状态、权限、数据一致性和关键约束。
- Agent Runtime 与具体业务领域解耦。
- 系统设计不绑定单一模型供应商或 Agent Framework。
- 学习决策应建立在真实学习证据之上。
- 优先保证系统可靠性，而不是追求架构复杂度。

## 2. 路线图概览（Roadmap Overview）

项目按照 12 周进行规划，分为六个阶段。

| 阶段 | 周期 | 阶段名称 | 核心目标 |
|---|---|---|---|
| Phase 0 | Week 1–2 | Agent Engineering Foundation | 建立 Agent Runtime 工程基础 |
| Phase 1 | Week 3–4 | Learning Domain & Planning | 建立学习领域模型和学习规划能力 |
| Phase 1.5 | 2 天（接在 Week 4 后） | Persistence & Application Services | 补 Phase 0–1 遗留：仓储层与应用层编排 |
| Phase 2 | Week 5–6 | AI Tutor & Learning Context | 实现具备学习上下文的 AI 教学 |
| Phase 3 | Week 7–8 | Practice & Assessment | 实现练习、评估和知识掌握度分析 |
| Phase 4 | Week 9–10 | Adaptive Learning | 实现基于学习状态的动态学习调整 |
| Phase 5 | Week 11–12 | Productization & Delivery | 完成产品化、工程验证和项目交付 |

阶段之间存在依赖关系，原则上应先完成当前阶段的核心验收，再进入下一阶段。

如果前置阶段存在影响后续功能的关键问题，应优先解决，不为了满足时间节点而牺牲工程质量。

---

## 3. 阶段规划（Phase Roadmap）

### Phase 0：Agent Engineering Foundation

**周期：Week 1–2**

**阶段目标：** 建立可靠的 Agent Runtime 基础，理解并掌握 Agent Engineering 的核心技术与工程实践。

本阶段以工程基础建设和系统性技术学习为主，不追求完整产品功能。

#### 核心工作

1. LLM & Tool System
   - LLM 接入与调用抽象。
   - Prompt Engineering。
   - Tool Calling。
   - Tool Schema 与参数校验。
   - MCP 基础与工具集成。

2. Agent Runtime
   - Agent 执行生命周期。
   - ReAct Loop。
   - Agent State。
   - Session 管理。
   - Execution Context。
   - Runtime Architecture。

3. Reliable Execution
   - 异常处理。
   - 超时与重试。
   - 任务状态管理。
   - 幂等性。
   - 执行恢复。
   - 持久化基础。

4. Policy & Human-in-the-Loop
   - 工具权限控制。
   - Tool Policy。
   - Human-in-the-Loop。
   - 高风险操作确认。
   - Agent 安全边界。

5. Memory & RAG
   - 短期记忆与长期记忆。
   - Context Management。
   - Embedding。
   - Vector Search。
   - RAG 基础架构。

6. Observability & Evaluation
   - Agent Tracing。
   - Logging 与 Metrics。
   - Agent Evaluation。
   - 基础评估数据集。
   - 执行过程分析。

#### 阶段交付物

- [x] 可运行的基础 Agent Runtime。
- [x] LLM 调用抽象。
- [x] Tool Calling 与工具执行机制。
- [x] Agent State 与 Session 管理。
- [x] 基础 Memory 与 RAG 能力。
- [x] 工具权限与安全策略。
- [x] 基础执行追踪能力。
- [x] 基础 Agent Evaluation。
- [x] Agent Runtime Architecture 文档。
- [x] 关键架构决策记录（ADR）。

#### 阶段验收标准

- [x] Agent 能够理解用户输入并完成多轮交互。
- [x] Agent 能够根据任务选择并调用工具。
- [x] Agent 能够管理执行状态和 Session。
- [x] 工具执行异常能够得到合理处理。
- [x] 关键执行过程能够追踪。
- [x] 具备基本的工具安全控制。
- [x] 能够通过评估用例验证基础 Agent 行为。

阶段验收报告：[phase-0-acceptance.md](phase-0-acceptance.md)（逐条映射到可执行证据）。

---

### Phase 1：Learning Domain & Planning

**周期：Week 3–4**

**阶段目标：** 建立 AI Learning Coach 的核心业务模型，使系统能够理解学习目标、组织知识结构并生成结构化学习计划。

#### 核心工作

1. Learning Domain
   - 学习领域模型。
   - 学习主题与课程管理。
   - 知识点管理。
   - 知识依赖关系。
   - 知识结构组织。

2. Learner Profile
   - 学习者基本信息。
   - 学习背景。
   - 已有知识与技能。
   - 学习偏好。
   - 学习目标与约束。

3. Learning Diagnosis
   - 初始能力诊断。
   - 知识基础分析。
   - 学习能力评估。
   - 知识缺口识别。
   - 诊断结果结构化。

4. Learning Planning
   - 学习目标拆解。
   - 知识点学习顺序。
   - 学习任务生成。
   - 学习计划结构化。
   - 学习计划持久化。

#### 阶段交付物

- [x] Learning Domain 数据模型（ADR-0015）。
- [x] Knowledge Structure 数据模型（知识点 + requires / part_of 关系，含闭包查询）。
- [x] Learner Profile。
- [x] Learning Goal 管理（状态机 + 结构化约束 + 知识点绑定 + 到 `GoalSpec` 的映射，ADR-0017）。
- [x] Learning Progress 数据模型（知识点级学习状态 + 归属与派生查询，ADR-0018）。
- [x] 领域模型评审与 Phase 1 建模收口（ADR-0019；含四聚合集成测试）。
- [x] Learning Diagnosis 数据模型（三态判定 + 准入条件，ADR-0020）。
- [x] 诊断题生成（两层校验 + 带反馈重试 + 不合格不外流，ADR-0021）。
- [x] 诊断评估（映射 + 汇总 + 降级报告，ADR-0023）。
- [ ] Learning Diagnosis 流程（应用层编排与持久化）。
- [x] 学习计划生成（粒度对齐知识点 + 依赖顺序 + 时间约束，ADR-0024）。
- [x] 计划版本化（修订 vs 全新计划 + 生成依据 + 查询规则，ADR-0025）。
- [x] Learning Plan 生成能力（Topic 13，Phase 0 已交付）。
- [x] 学习计划持久化机制（会话快照，ADR-0009）。
- [x] 阶段验收报告（`docs/product/phase-1-acceptance.md`）。
- [x] 遗留问题台账（`docs/product/open-issues.md`；Phase 0–1 的未决问题与插入点）。
- [x] Learning Domain Architecture 文档（`docs/engineering/domain.md`）。

#### 阶段验收标准

评审结论（ADR-0019）：领域模型支撑 5/7 条；未达标项全部落在策略层与持久化，
不是模型形状问题。

- [ ] 能够创建和管理学习领域。（缺持久化与应用层编排：模型齐了，「管理」只在内存里成立）
- [x] 能够组织知识点及其依赖关系。
- [x] 能够创建学习目标。
- [ ] 能够根据学习者背景开展初始诊断。（Topic 20/22：诊断机制齐了——出题、作答、
  评估、判定、准入；仍缺「根据背景决定诊断什么」的选题策略与应用层编排）
- [ ] 能够识别初步知识缺口。（Topic 45：薄弱点判定；逐知识点判定已由 ADR-0020 给出）
- [x] 能够生成结构化、可执行的学习计划。
- [x] 学习计划能够持久化并被后续模块使用。

---

### Phase 1.5：Foundation Remediation

**周期：2 天（接在 Week 4 之后）**

**阶段目标：** 补上 Phase 0–1 验收里反复被推迟的两条缺口——**学习领域仓储层**与
**应用层编排**。

这两条不解决，Phase 2 起每个主题都会各自发明一套存储与编排，到 Phase 5 接 API 时
统一返工。独立成阶段而不是塞进 Phase 1，是因为它们是**补 Phase 0–1 的账**，不是
Phase 1 的新功能——Phase 1 的领域层已验收（[`phase-1-acceptance.md`](./phase-1-acceptance.md)）。

#### 核心工作

1. Persistence Baseline
   - 仓储协议与 `to_dict` / `from_dict` 的形状。
   - PostgreSQL schema（目标 + 迁移历史、进度、诊断 + 证据、计划版本、题目）。
   - **写入路径复用领域层不变量**（ADR-0015 的硬要求）。
   - 版本号与并发写。
2. Application Services
   - 用例编排：诊断 → 进度 → 计划 → 落库。
   - 诊断与进度不一致时的处置规则（选边 + 报告）。
   - 「一次事务只改一个聚合」的写边界。

#### 阶段交付物

- [x] 学习领域仓储层（协议 + schema + 校验复用；ADR-0026）。
- [x] SQL 适配器。**✓✓（Day 68 ✓✓）**——**同一套契约,内存与 PostgreSQL 跑同一批断言** ✓✓（[ADR-0071](../architecture/decisions/0071-sql-adapter.md) ✓✓）✓✓。
- [x] 应用层用例服务（诊断 → 进度 → 计划；ADR-0027）。
- [x] 主题笔记：[`25-persistence-baseline.md`](../learning/topics/25-persistence-baseline.md)、
  [`26-application-services.md`](../learning/topics/26-application-services.md)。

#### 阶段验收标准

- [x] 目标、进度、诊断、计划版本可以落库并取回（**内存实现 + PostgreSQL schema +
  PostgreSQL 适配器** ✓✓——**两套实现跑同一批契约测试** ✓✓，**Day 68 ✓✓**）✓✓。
- [x] 绕过领域对象的非法数据进不去（解码重跑领域层不变量 + CHECK 约束）。
- [x] 诊断 → 进度 → 计划有一个可调用的用例。
- [x] 诊断与进度不一致时有确定处置且被报告。

---

### Phase 2：AI Tutor & Learning Context

**周期：Week 5–6**

**阶段目标：** 建立具备课程知识和学习者上下文的 AI Tutor，实现连续、个性化的教学交互。

#### 核心工作

1. Course Knowledge Management
   - 课程资料管理。
   - 文档解析。
   - 文档切分。
   - Embedding。
   - 向量索引。
   - 检索与召回。

2. RAG Engineering
   - Retrieval Pipeline。
   - Chunking 策略。
   - Metadata Filtering。
   - Context Construction。
   - 检索结果引用。
   - 检索质量评估。

3. Learning Context
   - 学习目标上下文。
   - 当前学习任务上下文。
   - 知识点上下文。
   - 学习者状态上下文。
   - Session Context。
   - Memory 管理。

4. AI Tutor
   - 知识讲解。
   - 概念解释。
   - 示例生成。
   - 引导式提问。
   - 苏格拉底式教学。
   - 基于学习进度调整教学方式。

#### 阶段交付物

- [x] 课程资料管理能力。（Day 27 已交付课程文档摄取：格式 + 部分成功 + 幂等 +
  知识点关联，ADR-0028；Day 28 已交付按材料类型选切分策略，ADR-0029；Day 29 已
  交付检索过滤、阈值与索引方案选择，ADR-0030；Day 30 已交付检索评估集、召回指标与
  策略对比，ADR-0031；Day 31 已交付引用支撑的处置与引用准确性评估，ADR-0033。）
- [x] RAG Pipeline。（Day 30 已交付检索管道与按来源去重；Day 32 已交付**上下文构造**
  （教学状态 + 依据的分段装配，ADR-0034）；Day 33–36 已**接进教学链路**：材料由
  Tutor 按问题检索、标记由同一个登记簿分配，ADR-0038。）
- [x] 检索结果来源追踪与引用。（Day 12 交付引用模型与校验器，ADR-0012；Day 31 交付
  **支撑门禁**（能不能交付）与**引用准确性评估**，ADR-0033。）
- [x] Learning Context 管理。（Day 32 已交付 Tutor 上下文构建：五段 + 固定优先级 +
  先丢整段 + 如实报告丢掉什么，ADR-0034；**接进运行时**待 Day 33。）
- [x] AI Tutor。（Day 32 已交付上下文装配，ADR-0034；Day 33 已交付**直接教学模式**
  （结构化输出 + worked example 指令 + 引用门禁 + 教学评估），ADR-0035；Day 34 已交付
  **苏格拉底式教学**（引导三阶段 + 模式切换 + 评估），ADR-0036；Day 35 已交付
  **教学 Session**（独立实体 + 逐条消息 + 持久化 + 上下文装载），ADR-0037；Day 36
  已交付 **AI Tutor v1**（用例编排 + 掌握度接口 + 有界的记忆视图 + 历史装载），
  ADR-0038。）
- [x] 教学 Session 管理。（Day 35 已交付学习会话：独立实体 + 逐条消息 + 持久化（仓储 /
  codec / 内存实现 / PostgreSQL schema，**已在真实库验证**）+ 会话上下文加载，
  ADR-0037；**跨会话的记忆接入**待 Day 36。）
- [x] 基础教学质量评估用例。（Day 33：教学评估用例 + 指标 + 装载；Day 34：苏格拉底
  式评估用例 + 模式对比。）
- [x] RAG 与 Context Engineering 设计文档。（Day 29–31 的 ADR-0030～0033 + Day 32 的
  ADR-0034 + Day 36 的 ADR-0038；工程说明见 `docs/engineering/rag.md` 与
  `docs/engineering/memory.md`。）

#### 阶段验收标准

- [x] 能够导入并索引课程资料。（Day 27–30 已交付；Day 36 的 Tutor **端到端串起来**：
  提问 → 检索 → 教学，材料由同一个登记簿分配标记 ✓。）
- [x] 能够根据问题检索相关知识。（Day 29–30 已交付；Day 36 接进教学链路 ✓。）
- [x] 教学内容能够关联知识来源。（Day 31：引用模型 + 校验 + **支撑门禁** + 准确性
  评估，ADR-0033。）
- [x] AI Tutor 能够结合学习目标开展教学。（Day 33 直接教学 + Day 36 的目标段装进
  上下文 ✓。）
- [x] AI Tutor 能够理解当前学习任务。（Day 35 会话 + Day 36 的焦点知识点与掌握度
  段 ✓。）
- [x] 多轮教学能够保持必要的上下文连续性。（Day 35 会话历史进运行时转录；Day 36 的
  跨会话历史进教学上下文 ✓。）
- [ ] 能够根据学习者情况调整教学内容和方式。（Day 36 已交付**上下文接入**（画像、
  掌握度、相关记忆进上下文 ✓）；**据此自动调整教学策略**属 Phase 4 的自适应
  学习 ✓✓——本阶段只保证「该带的带上了」，不保证「教法变了」。）
- [x] 具备基础的 RAG 质量评估能力。（Day 30 检索侧：召回 / MRR / 找全率 / 假阳性率，
  ADR-0031；Day 31 引用侧：校验器准确率 / 精确率 / 召回率 + 引用精确率 / 覆盖率 /
  编造率，ADR-0033。**真实语料与真嵌入的评估待有**——现有结论只覆盖机制。）

#### 阶段验收

- [x] **Phase 2 阶段验收报告**：[`phase-2-acceptance.md`](./phase-2-acceptance.md)
  ——七条机制层面全部达成；「依据学习者情况调整教学」与「效果提升」两条明确记为
  **未达成**并指明接手方 ✓✓。
- [x] **Week 6 Review**：[`ai-tutor-review.md`](./ai-tutor-review.md)——Day 32–36 的
  48 项计划全部兑现；遗留 R-1 ～ R-12 ✓。

---

### Phase 3：Practice & Assessment

**周期：Week 7–8**

**阶段目标：** 建立基于实际学习表现的练习与评估机制，使系统能够通过学习证据判断知识掌握情况。

#### 核心工作

1. Practice Generation
   - 基于知识点生成练习。
   - 基于学习目标生成任务。
   - 练习难度控制。
   - 练习任务管理。

2. Practice Execution
   - 练习提交。
   - 答案与过程记录。
   - 提交结果持久化。
   - 学习任务状态管理。

3. Assessment
   - 评估标准设计。
   - Rubric 管理。
   - 规则校验。
   - LLM 辅助评估。
   - 评估结果结构化。
   - 评估反馈生成。

4. Learner Knowledge Assessment
   - 知识点掌握度估计。
   - 学习薄弱点识别。
   - 错误类型分析。
   - 学习证据记录。
   - 评估结果追踪。

#### 阶段交付物

- [x] Practice 数据模型。（Day 37 已交付练习实体：四种类型 + 难度 + 带权重的考点
  映射 + 类型一致性校验 + 持久化（协议 / codec / 内存实现 / PostgreSQL schema，
  **已在真实库验证**），ADR-0039；**题目生成待 Day 38**。）
- [x] 练习生成能力。（Day 38 已交付：生成器（结构层 + 领域层 + **三道质量闸** +
  带反馈重试 ✓✓）+ 标识由内容推导（**按课程作用域** ✓✓）+ 应用层落库（**同内容
  不重复入库** ✓✓）+ **质量测试集**（数据驱动，三层覆盖 ✓✓），ADR-0040。）
- [x] 练习的触发关系。（Day 38 收尾：**学习者发起时按需出一道题** ✓✓——不在计划
  阶段批量生成 ✓✓；**题目 / 任务 / 提交三个模型分开** ✓✓；先查存量再生成 ✓✓；
  给学习者的视图**不含答案** ✓✓；编排归应用层 `PracticeWorkflow` ✓✓，
  ADR-0041。**接线未做** ✓✓——落地在 Day 39 及之后 ✓✓。）
- [ ] 练习提交与记录能力。（**部分交付**：Day 39 已交付**提交模型**（每次作答一条
  记录 ✓✓ + 尝试序号 ✓✓ + 状态机 ✓✓ + **重复提交按「有没有新信息」处理** ✓✓）+
  持久化（协议 / codec / 内存实现 / PostgreSQL schema，**已在真实库验证** ✓✓）+
  应用层服务 ✓✓，ADR-0042。**未交付**：评估结果模型 ✓✓（Day 40+）、**练习任务
  模型与任务管理** ✓✓（ADR-0041 §1 ✓✓）、提交 → 证据 → 掌握度的回写 ✓✓
  （Day 43–44 ✓✓）。）
- [x] Assessment Rubric。（Day 40 已交付**评分标准模型**（维度 + 档位 + 权重 + **知识点
  指向** ✓✓ + 三条构造期硬约束 ✓✓ + 三种结构 ✓✓）+ **规则评分** ✓✓（完全确定性
  ✓✓）+ **错误分类** ✓✓（missing / incorrect / incomplete ✓✓）+ **二元判定** ✓✓
  （含「判不了」 ✓✓）+ 持久化（协议 / codec / 内存实现 / PostgreSQL schema，
  **已在真实库验证** ✓✓），ADR-0043。）
- [x] 自动评估能力。（Day 40 交付**规则评分** ✓✓（完全确定性 ✓✓）；Day 41 交付
  **LLM 判官** ✓✓（档位封闭 ✓✓ + **依据逐字** ✓✓ + **分歧记录** ✓✓），
  ADR-0044。）
- [x] 结构化评估结果。（Day 40 已交付：逐维度的判定 / 分数 / 错误 / 反馈 ✓✓ +
  总分 ✓✓ + 二元判定 ✓✓，ADR-0043；Day 41 补上**评分依据** ✓✓（逐字来自作答
  ✓✓）与**分歧记录** ✓✓，ADR-0044。）
- [x] Mastery Estimation 基础实现。（Day 43 已交付：**Beta 后验更新** ✓✓（先验 (1,1)
  ✓✓——**一次作答不足以定论** ✓✓）+ `EstimatedMastery` ✓✓ + `EvidenceMasterySource`
  ✓✓（**掌握度从证据现算，不落库** ✓✓）+ 评估留档 ✓✓（**评估是事实，证据是派生视图**
  ✓✓），ADR-0046。）
- [x] Mastery Confidence 置信度估计。（Day 44 已交付：**同一个后验的两个数** ✓✓——
  **均值是掌握度 ✓✓，散布是置信度** ✓✓（`置信度 = 1 − 后验标准差 / 先验标准差`
  ✓✓，**基准是先验本身** ✓✓）；**难度只影响可靠度** ✓✓（`basic` 1.0 / `intermediate`
  0.7 / `advanced` 0.5 ✓✓——**这三个数字没有实证** ✓✓，**值等校准** ✓✓）；**证据过期是
  策略** ✓✓（领域层不做衰减 ✓✓）；**重复评估覆盖 + 领域层再挡一道** ✓✓；**没有「证据
  不足」的阈值** ✓✓（**置信度自己会说** ✓✓），ADR-0047。**证据可靠性的真实校准待 Day
  46** ✓✓。）
- [x] E2E Validation 端到端验证。（Day 56 已交付：**整条学习闭环串起来跑** ✓✓——
  **诊断 → 计划 → 学习 → 练习 → 评估 → 适应 → 新版本** ✓✓（**真的仓储、真的领域规
  则、真的应用层服务** ✓✓，**没有一个 mock** ✓✓）；**修掉四个核心流程问题** ✓✓：
  **范围外的缺口不再混进计划** ✓✓（**范围由目标定** ✓✓，ADR-0024 ✓✓）、**插入的单
  元排在自己的后继之前** ✓✓、**改理由不再覆盖「目标要求掌握」** ✓✓（**理由是加不
  是换** ✓✓）、**版本摘要不再把「只改理由」说成「内容没变」** ✓✓；**补上应用层的
  自适应用例编排** ✓✓（**`AdaptationService`** ✓✓——**闭环从来没整条跑过** ✗✗），
  ADR-0059。**学习者侧的确认入口仍欠** ✗✗（**API 层** ✗✗，Day 58 ✓✓）✓✓。）
- [x] Explainability 可解释性。（Day 55 已交付：**解释只能从决策派生** ✓✓——**说辞
  会漂，派生不会** ✓✓；**统一形状** ✓✓（**结论 / 判断依据 / 证据 / 变更明细** ✓✓，
  ADR-0058 ✓✓）；**带指纹，漂了能报出来** ✓✓（**逐项比对** ✓✓）。**界面怎么展示是
  API 层** ✗✗（Day 58 ✓✓）✓✓；**诊断、评估、生成的解释还没接** ✗✗ ✓✓。）
- [x] Plan Adaptation Policy 自适应策略。（Day 54 已交付：**触发是事实不是阈值** ✓✓
  （**证据 / 范围 / 复习 / 顺序** ✓✓）；**约束可检查** ✓✓（`check_constraints` ✓✓）；
  **人工确认边界只有一条** ✓✓（**动了「承诺」就要人点头** ✓✓——**顺序不算承诺** ✓✓），
  ADR-0057。**确认机制本身没实现** ✗✗（**API 层** ✗✗）；**`PlanBasis` 少记了时间承
  诺** ✗✗（**欠账已记下** ✗✗）✓✓。）
- [x] Learning Reflection 学习复盘。（Day 53 已交付：**三段结构照搬 Agent 的反思** ✓✓
  （**结论 / 判断依据 / 证据** ✓✓）；**摆事实、说依据、给下一步** ✓✓；**不宣称「效果」**
  ✓✓（**没有对照就没有效果结论** ✓✓）；**失败原因从评估记录里抽** ✓✓；**派生视图** ✓✓
  ，ADR-0056。**「为什么没学会」仍然答不了** ✗✗（**那要诊断** ✓✓）✓✓。）
- [x] Review Scheduling 复习调度。（Day 52 已交付：**间隔从复习历史里算** ✓✓（**连续记住
  就拉长，忘一次退回起点** ✓✓）；**复习是提取练习** ✓✓（**「说出它」** ✓✓）；**复习没
  通过回退「学习中」** ✓✓（**`learned → in_progress`** ✓✓，**新增 `reviewed` 来源**
  ✓✓）；**复习任务就是学习单元** ✓✓，ADR-0055。**两个参数未校准** ✓✓（**要拟合半衰期**
  ✓✓，Day 63 ✓✓）；**复习记录还没持久化** ✗✗（**Phase 4 收口** ✓✓）✓✓。）
- [x] Plan Versioning 计划版本化核对。（Day 51 已交付：**逐条核对 ADR-0025** ✓✓——
  **决策七条全部已有** ✓✓；**补三样** ✓✓：**版本号连续由领域层拦** ✓✓（**Day 25 记
  的欠账** ✓✓）、**任意两版都能比** ✓✓、**变更历史是视图** ✓✓（**每行一句话** ✓✓），
  ADR-0054。**清理 / 归档策略仍欠** ✗✗（**Phase 4 收口** ✓✓）；**结构性调整仍欠** ✗✗ ✓✓。）
- [x] Plan Adaptation 计划自适应。（Day 50 已交付：**策略是可查的规则** ✓✓——**插入
  ✓✓、改理由** ✓✓、**重排** ✓✓、**只加不减** ✓✓；**「为什么这么调」进版本** ✓✓；
  **没变化就不算调整** ✓✓（ADR-0025 ✓✓）；**调整后的计划直接成为一个版本** ✓✓，
  ADR-0053。**触发条件由调用方决定** ✓✓ ✓✓。）
- [x] Weakness Analysis 弱点分析。（Day 49 已交付：**前置不足识别** ✓✓——**判据是
  学习状态，不是掌握度阈值** ✓✓；**关联分析** ✓✓——**卡住谁** ✓✓ + **传递影响**
  ✓✓；**排序按影响面** ✓✓（**先补地基** ✓✓）；**补习任务就是学习单元** ✓✓，
  ADR-0052。**「为什么没学会」的归因留给诊断** ✓✓；**隐藏前置检测要学习数据**
  ✓✓（Day 63 ✓✓）✓✓。）
- [x] Learning Path 学习路径。（Day 48 已交付：**依赖是硬约束，需要程度是软目标**
  ✓✓——**优先级拓扑序** ✓✓（**在就绪的候选里挑最急的** ✓✓）；**关键路径** ✓✓
  （**时间约束的下界** ✓✓）；**超载报告分开报「容量」与「依赖」** ✓✓（`critical_days`
  ✓✓ / `capacity_days` ✓✓）；**默认行为不变** ✓✓，ADR-0051。**不做全局最优** ✓✓
  （**NP-hard** ✓✓）；**估时仍未校准** ✓✓（P1-F ✓✓）。）
- [x] Knowledge Dependency 知识依赖分析。（Day 47 已交付：**关系模型不动** ✓✓
  （Day 16 ✓✓ / ADR-0016 ✓✓）——**补三个查询** ✓✓：**直接后继** ✓✓（**出度** ✓✓）、
  **依赖深度** ✓✓（**拓扑分层** ✓✓）、**成环检查** ✓✓（**与构造走同一条路** ✓✓）；**
  方向钉在测试里** ✓✓ ✓✓），ADR-0050。**中心性与「隐藏前置」留给 Day 49** ✓✓。）
- [x] Assessment Evaluation 评估评估与收口。（Day 46 已交付：**评估集写两套期望**
  ✓✓——**`expect_rule`** ✓✓ 与 **`expect_human`** ✓✓，**不一致就是规则的偏差**
  ✓✓；**假阳性 / 假阴性分开报** ✓✓（**假阳性更危险** ✓✓）；**掌握度回归基线**
  ✓✓；**评估结果回写进度** ✓✓（**判据是 rubric 的结论，不是阈值** ✓✓），ADR-0049。
  **判官的一致性仍要真实模型** ✓✓（ADR-0044 §边界 ✓✓）✓✓。）
- [x] Weakness Detection 薄弱点识别。（Day 45 已交付：**第三层解读** ✓✓——证据 →
  掌握度/置信度 → **薄弱点** ✓✓；**谁算薄弱** ✓✓（**有证据** ✓✓ + **掌握度低于
  模型中点 0.5** ✓✓ + **有置信度** ✓✓）；**紧急度 = (1 − 掌握度) × 置信度** ✓✓——
  **没有阈值** ✓✓；**两级排序** ✓✓（**根因优先** ✓✓ → 紧急度降序 ✓✓）；**每条判断
  都能解释** ✓✓（**依据是证据标识** ✓✓），ADR-0048。**「补什么」与「改计划」留给
  Phase 4** ✓✓。）
- [x] Learning Evidence 数据模型。（Day 42 已交付：**证据是某个知识点上的事实**
  ✓✓——分数（表现 ✓✓）× 分量（占比 ✓✓），来源分**诊断 / 练习** ✓✓；**判不了就没有
  证据** ✓✓；持久化（协议 / codec / 内存实现 / PostgreSQL schema，**已在真实库验证**
  ✓✓），ADR-0045。）
- [x] Assessment Evaluation Dataset。（Day 46 已交付：`evals/assessment.json` ✓✓——
  **每条用例两套期望** ✓✓（`expect_rule` ✓✓ / `expect_human` ✓✓）；**评分标准写在
  顶层共用一份** ✓✓；`evals/mastery.json` ✓✓（**掌握度与置信度一起锁** ✓✓）✓✓。）

#### 阶段验收标准

> **2026-11-30 更新** ✓✓（Day 46 收口 ✓✓）：逐条核对过 ✓✓——**结论见
> [`phase-3-acceptance.md`](./phase-3-acceptance.md)** ✓✓。

- [x] 能够根据知识点生成练习。（**能力有** ✓✓（Day 38 ✓✓）；**学习者侧的触发入口
  未做** ✓✓——**同下条** ✓✓（ADR-0041 §1 ✓✓，Day 58 ✓✓）✓✓）
- [ ] 学习者能够提交练习结果。（**模型与服务有** ✓✓（Day 39 ✓✓）；**学习者侧入口
  未做** ✓✓——**那是 API 层的事** ✓✓（**「点一下出题」是用户动作** ✓✓，Day 58
  ✓✓；ADR-0041 §1 ✓✓）✓✓）
- [x] 系统能够根据明确的评估标准进行评价。（Day 40 ✓✓）
- [x] 能够结合规则和 LLM 完成评估。（Day 40 ✓✓ + Day 41 ✓✓）
- [x] 能够生成结构化反馈。（Day 40 ✓✓——逐维度反馈与依据 ✓✓）
- [x] 能够识别知识薄弱点。（Day 45 ✓✓——**紧急度排序 + 根因优先** ✓✓）
- [x] 能够基于实际练习结果更新初步掌握度。（Day 43–44 ✓✓——**掌握度与置信度** ✓✓）
- [x] 评估过程和结果具备可追踪性。（Day 43 ✓✓——**评估留档 + 依据是证据标识** ✓✓）

---

### Phase 4：Adaptive Learning

**周期：Week 9–10**

**阶段目标：** 建立基于学习者知识状态和实际学习证据的动态调整能力，实现学习计划的持续优化。

#### 核心工作

1. Learner Modeling
   - 学习者知识状态。
   - 知识点掌握度。
   - 学习历史。
   - 学习表现。
   - 学习信心与不确定性。

2. Knowledge State Analysis
   - 知识依赖分析。
   - 知识缺口分析。
   - 薄弱点识别。
   - 知识掌握情况变化。
   - 学习进度分析。

3. Adaptive Planning
   - 学习计划调整。
   - 学习任务重新排序。
   - 学习路径调整。
   - 学习任务难度调整。
   - 补充学习内容。
   - 复习任务生成。

4. Plan Management
   - 学习计划版本管理。
   - 计划调整记录。
   - 调整原因说明。
   - 学习者确认机制。
   - 计划执行状态管理。

5. Learning Reflection
   - 学习过程总结。
   - 学习效果复盘。
   - 阶段性能力分析。
   - 下一阶段学习建议。

#### 阶段交付物

- [ ] Learner Knowledge State。
- [ ] 知识掌握度更新机制。
- [ ] Knowledge Gap Analysis。
- [ ] Adaptive Planning Engine。
- [ ] Learning Path Adjustment。
- [ ] Learning Plan Versioning。
- [ ] 学习计划调整解释机制。
- [ ] Learning Reflection。

#### 阶段验收标准

- [ ] 能够持续更新学习者知识状态。
- [ ] 能够根据学习证据识别知识薄弱点。
- [ ] 能够分析知识依赖关系对学习路径的影响。
- [ ] 能够根据学习表现调整后续学习计划。
- [ ] 能够记录计划调整历史。
- [ ] 能够向学习者解释调整原因。
- [ ] 学习者能够理解并控制计划调整。
- [ ] 能够形成完整的学习复盘。

---

### Phase 5：Productization & Delivery

**周期：Week 11–12**

**阶段目标：** 完成产品化交付，将前面构建的能力整合为一个可运行、可演示、可评估的完整工程项目。

#### 核心工作

1. Application API
   - 核心业务 API。**✓✓（Day 57）**——**五个资源 + 统一错误响应** ✓✓。
   - Agent API。
   - 异步任务 API。**vv(Day 58)**--**任务 + SSE + 学习者侧确认入口** vv。
   - 持久化。**✓✓（Day 68 ✓✓）**--**PostgreSQL 适配器 + 连接池跟着应用走** ✓✓（[ADR-0071](../architecture/decisions/0071-sql-adapter.md) ✓✓）✓✓。
   - API 参数校验。**✓✓（Day 57）**——**Pydantic 模型即校验** ✓✓。
   - API 异常处理。**✓✓（Day 57）**——**五种错误一个形状** ✓✓。

2. User Interface
   - 基础 Web UI。**vv(Day 59)**--**静态页 + 原生脚本,无构建步骤** vv。
   - 学习目标展示。**vv(Day 59)**--**目标列表 + 新建 + 激活** vv。
   - 学习计划展示。**vv(Day 59)**--**时间线 + 版本历史 + 确认入口** vv。
   - AI Tutor 交互。**vv(Day 60)**--**会话 + 对话 + 练习 + 反馈** vv。
   - 练习与评估展示。**vv(Day 60)**--**提交即得反馈;答案不外泄** vv。
   - 学习进度展示。**vv(Day 59)**--**按知识点的状态 + 下一步** vv。
   - 学习看板。**vv(Day 61)**--**一屏看完;先说下一步** vv。**✓✓（Day 79 ✓✓）**--**到期复习排进计划** ✓✓--**到期的事先做** ✓✓（[ADR-0083](../architecture/decisions/0083-review-in-plan.md) ✓✓）✓✓**✓✓（Day 70 ✓✓）**--**接上到期复习** ✓✓--**带名字、带时刻、带为什么** ✓✓（[ADR-0074](../architecture/decisions/0074-dashboard-due-reviews.md) ✓✓）✓✓。**✓✓（Day 77 ✓✓）**--**复习能直接开始** ✓✓--**看板报事实也指路** ✓✓（[ADR-0081](../architecture/decisions/0081-review-link-and-params.md) ✓✓）✓✓
   - 数据可视化取舍。**vv(Day 61)**--**只用两种徽标;不画图表** vv。
   - **界面的视觉覆盖** ✓✓。**✓✓（Day 71 ✓✓）**--**真浏览器点** ✓✓--**CI 里缺浏览器就红** ✓✓（[ADR-0076](../architecture/decisions/0076-ui-in-ci.md) ✓✓）✓✓
   - **部署用上数据库并在 Linux 上验** ✓✓。**✓✓（Day 80 ✓✓）**--**数据活过容器重启** ✓✓--**CI 里有 Docker 作业** ✓✓（[ADR-0084](../architecture/decisions/0084-docker-linux-validation.md) ✓✓）✓✓
   - **界面页面之间带上下文，升级之后不白屏** ✓✓。**✓✓（Day 81 ✓✓）**--**进度页不再是死胡同** ✓✓--**资源地址带内容指纹** ✓✓（[ADR-0085](../architecture/decisions/0085-ui-context-and-assets.md) ✓✓）✓✓
   - **界面按学习动线重做的方案** ✓✓。**✓✓（Day 82 ✓✓）**--**先出方案，代码另开一轮** ✓✓--[**界面方案**](./ui-plan.md) ✓✓ ✓✓

3. Observability
   - Agent Execution Tracing。
   - 业务事件追踪。
   - 关键 Metrics。
   - 日志管理。
   - 错误分析。

4. Reliability & Security
   - 核心链路测试。**vv(Day 64)**--**八种故障注入** vv。
   - 异常恢复测试。**vv(Day 64)**--**[可靠性报告](reliability-report.md)** vv。
   - 工具安全测试。
   - 权限控制验证。**vv(Day 65)**--**[安全评审报告](security-review.md)** vv。
   - 数据一致性验证。**vv(Day 65)**--**[威胁模型](../engineering/threat-model.md)** vv。
   - Agent 可靠性评估。

5. Evaluation
   - Agent Evaluation Dataset。**vv(Day 62)**--**5 个套件 / 17 条用例** vv。
   - Learning Evaluation Dataset。**vv(Day 63)**--**五套 + 四个新口径** vv。
   - 端到端测试。
   - 评估结果分析。**vv(Day 62)**--**[Agent 评估报告](agent-evaluation-report.md)** vv。
   - 关键质量指标。**vv(Day 63)**--**[学习评估报告](learning-evaluation-report.md)** vv。

6. Documentation & Delivery
   - 项目架构文档。
   - API 文档。
   - 部署文档。
   - 开发文档。
   - ADR 整理。
   - Demo 场景。
   - 技术总结。
   - 文档的入口层与分层主线。**✓✓（Day 82 ✓✓）**--**`docs/README.md` 是唯一入口** ✓✓--**架构文档以四层为主线重写** ✓✓--**数字配现查命令** ✓✓（[ADR-0086](../architecture/decisions/0086-docs-index-and-layered-core.md) ✓✓）✓✓

#### 阶段交付物

- [x] 完整的后端 API。**vv(Day 57–63 ✓✓)**
- [x] **阶段验收报告** ✓✓。**✓✓（Day 72 ✓✓）**--[**Phase 5 验收报告**](./phase-5-acceptance.md) ✓✓--**三条没达成，写清了谁来接** ✓✓ ✓✓
- [x] **练习的生成有入口** ✓✓。**✓✓（Day 75 ✓✓）**--**端点 + 界面按钮** ✓✓--**「机制有、端点无」消了** ✓✓（[ADR-0079](../architecture/decisions/0079-exercise-generation-entry.md) ✓✓）✓✓
- [x] 核心业务状态持久化。**✓✓（Day 68 ✓✓）**--**「数据活过进程重启」有测试为证** ✓✓（[ADR-0071](../architecture/decisions/0071-sql-adapter.md) ✓✓）✓✓
- [x] 计划自适应真的落版本。**✓✓（Day 69 ✓✓）**--**到期复习接进自适应** ✓✓（[ADR-0073](../architecture/decisions/0073-due-reviews-into-adaptation.md) ✓✓）--**不用人点头的那条路也落版本** ✓✓ ✓✓
- [x] API 认证。**vv(Day 67 ✓✓)**--**每学习者一把密钥** ✓✓，**学习者与目标作用域的端点都保护了** ✓✓（[ADR-0070](../architecture/decisions/0070-api-authentication.md) ✓✓）✓✓
- [x] 基础 Web UI。**vv(Day 59–61 ✓✓)**--**Day 70 补上了凭证** ✓✓--**Day 67 的认证把界面打瞎了三天** ✓✓（[ADR-0075](../architecture/decisions/0075-ui-credentials.md) ✓✓）✓✓
- [x] 完整学习流程演示。**vv(Day 66 ✓✓)**--**`docs/product/demo-guide.md`** ✓✓
- [x] **一键造一个能看的学习者** ✓✓。**✓✓（Day 78 ✓✓）**--**`examples/seed_demo.py`** ✓✓--**看板上的每一格都是真算出来的** ✓✓--**进度来自诊断、计划来自规划器、薄弱点来自一次答错的作答** ✓✓（[ADR-0082](../architecture/decisions/0082-seed-demo.md) ✓✓）✓✓
- [ ] Agent Observability。**（Trace / Metrics 已有 ✓✓，OpenTelemetry 未接）** ✗✗
- [x] 核心链路测试。**vv(Day 64 ✓✓)**--**八种故障注入** ✓✓
- [x] Agent Evaluation。**vv(Day 62 ✓✓)**
- [x] Learning Evaluation。**vv(Day 63 ✓✓)**
- [x] 部署与运行文档。**vv(Day 66 ✓✓)**--**Docker + Compose** ✓✓
- [x] 完整架构文档。**vv(Day 66 ✓✓)**
- [x] 项目 Demo。**vv(Day 66 ✓✓)**
- [x] 项目技术总结。**✓✓（Day 74 ✓✓）**--[**技术总结**](../technical-summary.md) ✓✓--**先读这一篇** ✓✓（[ADR-0078](../architecture/decisions/0078-technical-summary.md) ✓✓）✓✓

#### 阶段验收标准

**逐条核对见** [**Phase 5 验收报告**](./phase-5-acceptance.md) ✓✓。

- [x] 系统能够正常部署和运行。**✓✓（Day 66 ✓✓）**--**Docker Compose 验过** ✓✓--**只在 macOS 上** ✗✗--**Linux 没验** ✗✗ ✓✓
- [x] 核心业务状态能够持久化。**✓✓（Day 68 ✓✓）**--**同一套契约,两种实现,同一批断言** ✓✓ ✓✓
- [x] 学习者能够通过系统完成完整学习闭环。**✓✓（Day 72 ✓✓）**--**真浏览器里九步走完** ✓✓ ✓✓
- [x] 各业务模块之间能够正确协作。**✓✓（Day 56 ✓✓ + Day 72 ✓✓）**--**端到端 + 浏览器闭环** ✓✓ ✓✓
- [x] 核心业务状态能够持久化。**✓✓（同第 2 条 ✓✓）**--**这一行在路线图里写重了** ✗✗ ✓✓
- [ ] Agent 执行过程能够追踪。**部分达成** ✗✗--**Trace / Metrics 有** ✓✓--**界面看不到、OpenTelemetry 没接** ✗✗--**S-2 与 P5-5 一起做** ✗✗ ✓✓
- [x] 核心功能具备自动化测试。**✓✓（Day 72 ✓✓）**--**1823 条,覆盖率 96.02%** ✓✓--**含真浏览器用例** ✓✓ ✓✓
- [x] 系统具备必要的安全和异常处理机制。**✓✓（Day 65/67 ✓✓）**--**安全评审 + 威胁模型 + 认证 + 统一错误体** ✓✓ ✓✓
- [x] 具备可复现的评估用例。**✓✓（Day 62/63 ✓✓）**--**5 个 Agent 套件 + 学习侧 + 可靠性** ✓✓ ✓✓
- [x] 能够通过 Demo 清晰展示产品价值和工程能力。**✓✓（Day 66 ✓✓）**--**三条演示路线** ✓✓--**今天用真浏览器走了一遍** ✓✓ ✓✓

---

## 4. 关键里程碑（Milestones）

| 里程碑 | 时间 | 预期成果 | 验收重点 |
|---|---|---|---|
| M1：Runtime Foundation | Week 2 | 基础 Agent Runtime | 工具执行、状态管理、可靠性、可观测性 |
| M2：Learning Core | Week 4 | 学习领域与学习规划 | 知识结构、诊断、学习计划 |
| M3：AI Tutor | Week 6 | 具备学习上下文的 AI Tutor | RAG、教学质量、上下文连续性 |
| M4：Assessment | Week 8 | 练习与评估系统 | 学习证据、评估质量、掌握度 |
| M5：Adaptive Learning | Week 10 | 自适应学习能力 | 知识状态、计划调整、可解释性 |
| M6：Project Delivery | Week 12 | 完整项目交付 | 端到端闭环、可靠性、评估和 Demo |

**M1 + M2 共同构成 MVP**；MVP 的定义与四条判断标准见
[`mvp.md`](./mvp.md)。M3 之后（Tutor、练习评估、自适应）不属于 MVP 范围。

## 5. 跨阶段工程建设（Cross-Phase Engineering）

以下工程能力不是某一个阶段的独立功能，而是需要贯穿整个项目。

| 工程领域 | 建设重点 | 主要阶段 |
|---|---|---|
| Agent Runtime | 执行生命周期、状态管理、工具调用 | Phase 0–5 |
| Reliability | 异常处理、重试、幂等、恢复 | Phase 0–5 |
| Security | 权限控制、工具安全、输入输出约束 | Phase 0–5 |
| Memory & Context | Session、短期记忆、长期记忆、上下文管理 | Phase 0–5 |
| RAG | 知识检索、引用、检索评估 | Phase 0–5 |
| Observability | Tracing、Logging、Metrics | Phase 0–5 |
| Evaluation | Agent Evaluation、Learning Evaluation | Phase 0–5 |
| Data Management | 业务数据模型、状态持久化、数据一致性 | Phase 1–5 |
| Testing | 单元测试、集成测试、端到端测试 | Phase 0–5 |
| Documentation | Architecture、ADR、技术文档 | Phase 0–5 |

说明：

- Phase 0 建立基础机制。
- 后续阶段根据具体业务需求持续完善。
- Phase 5 对整体工程质量进行集中验证和交付。

## 6. 技术知识积累路线（Knowledge Development Roadmap）

项目开发与 Agent Engineering 系统性学习同步进行。

### 6.1 主教材

以《Build an AI Agent (From Scratch)》作为主要学习材料：

- Ch1–Ch8：重点阅读，结合代码实践理解核心概念。
- Ch9：概念性阅读，掌握相关设计思路。
- Ch10：系统性阅读，重点关注 Evaluation，并结合项目实践。

### 6.2 多来源交叉学习

避免只依赖单一本教材或单一技术体系，结合官方资料、工程实践和学术研究进行交叉验证。

| 资料来源 | 重点学习内容 |
|---|---|
| Anthropic | Building Effective Agents、Workflow Patterns、Evaluator-Optimizer |
| OpenAI | Agent 构建实践、Tool Calling、Agent Evaluation、Agents SDK |
| LangGraph | Runtime、Persistence、Memory、Human-in-the-Loop |
| MCP | Specification、Architecture、Tools、Resources、Authorization |
| OpenTelemetry | Traces、Metrics、Logs、Python Instrumentation |
| OWASP | Top 10 for Agentic Applications |
| NIST | Generative AI Risk Management Profile |
| 学术论文 | ReAct、RAG、Agent Memory、Agent Evaluation、Knowledge Tracing |

### 6.3 知识输出

围绕项目实践，至少形成以下技术主题的知识沉淀：

1. Agent Architecture & Runtime。
2. LLM & Tool Calling。
3. MCP & Tool Integration。
4. Agent State & Session Management。
5. Agent Memory & Context Engineering。
6. RAG Engineering。
7. Agent Reliability & Fault Tolerance。
8. Agent Security & Policy。
9. Agent Observability。
10. Agent Evaluation。
11. Learner Modeling。
12. Adaptive Learning。

计划形成四篇技术文章初稿：

- Agent Runtime Engineering：如何构建可靠的 Agent Runtime。
- Reliable Agent System：Agent 系统的可靠性设计。
- Memory and RAG Engineering：Agent Memory 与 RAG 工程实践。
- Agent Evaluation and Observability：Agent 评估与可观测性。

## 7. 项目完成标准（Definition of Done）

12 周项目周期结束时，至少满足以下要求：

### 产品层面

- [ ] 完成 AI Learning Coach 的核心学习闭环。
- [ ] 能够支持一个真实学习者完成 Agent Engineering 学习过程。
- [ ] 能够根据学习证据评估知识掌握情况。
- [ ] 能够根据学习状态调整学习计划。
- [ ] 能够展示学习进度与学习历史。

### 工程层面

- [ ] Agent Runtime 具备基本的可靠执行能力。
- [ ] 关键状态具备持久化能力。
- [ ] 工具执行具备安全控制。
- [ ] 关键执行过程具备可观测性。
- [ ] 核心 Agent 能力具备评估机制。
- [ ] 业务逻辑与 Agent Runtime 保持合理解耦。
- [ ] 具备必要的自动化测试。

### 知识积累层面

- [ ] 完成主教材重点章节学习。
- [ ] 完成关键官方资料与研究论文的交叉学习。
- [ ] 形成至少 10 篇主题知识笔记。
- [ ] 形成架构文档、ADR、Threat Model 和 Evaluation Design。
- [ ] 完成四篇技术文章初稿。
- [ ] 能够清晰解释关键架构设计、技术取舍和工程实践。

### 项目展示层面

- [ ] 代码仓库结构清晰。
- [ ] 项目能够独立部署和运行。
- [ ] README 能够清晰介绍项目。
- [ ] 提供架构图和核心设计文档。
- [ ] 提供端到端 Demo。
- [ ] 能够展示 Agent Engineering 的核心工程实践。
- [ ] 能够清晰说明项目的技术挑战与解决方案。

## 8. 路线图管理原则（Roadmap Governance）

1. 本路线图描述项目阶段目标和预期交付成果，不作为每日任务清单。
2. 阶段目标的可量化结果由阶段验收报告承载（如 `phase-0-acceptance.md`）。
3. 产品需求和长期产品方向由 `prd.md` 管理。
4. 当前阶段的实际实现边界由 `product-scope.md` 管理。
5. 技术架构和重要设计取舍由 Architecture 与 ADR 管理。
6. 每个阶段结束时进行阶段评审，确认交付物和验收标准。
7. 如果阶段目标、依赖关系或项目周期发生变化，应同步更新相关文档。
8. 不为追求技术覆盖面而引入与核心学习闭环无关的复杂功能。
9. 优先交付可运行、可验证、可解释的工程能力。

---

## 9. 相关文档（Related Documents）

| 文档 | 说明 |
|---|---|
| `prd.md` | 产品需求与长期产品方向 |
| `product-scope.md` | 当前产品范围与边界 |
| `roadmap.md` | 项目阶段规划与里程碑 |
| `architecture/` | 系统架构设计 |
| `ADR/` | 架构决策记录 |
| `docs/learning/` | 学习笔记与主题索引 |
| `docs/engineering/` | Agent 与 Learning Evaluation 等工程设计文档 |
| `backlog-priority.md` | **欠账优先级** ✓✓--**散在三处的欠账排成一条线** ✓✓ |
