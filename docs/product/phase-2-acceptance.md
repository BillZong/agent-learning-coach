# Phase 2 阶段验收（AI Tutor & Learning Context）

> 日期：2026-11-29 ｜ 阶段：Phase 2（Week 5–6） ｜ 结论：**机制层面通过，效果层面留给 Phase 3**

本文把路线图与 Plan.md 的验收标准逐条映射到**可执行的证据**。判据只有一条：
**能在仓库里跑出来的，才算证据**；文档描述只作补充。

Phase 2 覆盖 MVP（[`mvp.md`](./mvp.md)）的 M3 部分——AI Tutor & Learning Context；
M1（Agent Engineering）与 M2（Learning Domain & Planning）分别在
[Phase 0 验收](phase-0-acceptance.md)、[Phase 1 验收](phase-1-acceptance.md) 中验收。

## 1. 验收标准

### 1.1 路线图的阶段验收标准

| # | 标准 | 证据（可执行） | 结论 |
| ---- | ---- | -------------- | ---- |
| 1 | 能够导入并索引课程资料 | `core/rag/loader.py`（Day 27）、`core/learning/documents.py`、Day 36 的 Tutor **端到端串起**（提问 → 检索 → 教学）；`tests/test_rag.py`、`tests/test_tutor_e2e.py` | 通过 |
| 2 | 能够根据问题检索相关知识 | `core/rag/retrieval.py`（Day 29–30）+ `MaterialSearch`（Day 30）+ Day 36 接进教学链路；`tests/test_retrieval*.py` | 通过 |
| 3 | 教学内容能够关联知识来源 | `core/rag/citation.py`（Day 31/12）+ **支撑门禁** `check_grounding` + `CitationValidator`；`tests/test_citation*.py` | 通过 |
| 4 | AI Tutor 能够结合学习目标开展教学 | `DirectTeacher`（Day 33）+ 上下文目标段（Day 32）；ADR-0035 | 通过 |
| 5 | AI Tutor 能够理解当前学习任务 | `LearningSession`（Day 35）+ 焦点知识点 + 掌握度段（Day 36）；ADR-0037 / 0038 | 通过 |
| 6 | 多轮教学能够保持必要的上下文连续性 | 会话历史进**运行时转录**（Day 35 / 36）、跨会话历史进**教学上下文**（Day 36）；`tests/test_tutor_e2e.py` | 通过 |
| 7 | 能够根据学习者情况调整教学内容和方式 | Day 36 已交付**上下文接入**（画像 / 掌握度 / 相关记忆进上下文 ✓） | **部分**——本阶段保证「该带的带上了」，**教法随状态改变属 Phase 4** ✓✓ |
| 8 | 具备基础的 RAG 质量评估能力 | Day 30 检索侧（召回 / MRR / 找全率 / 假阳性率）+ Day 31 引用侧（校验器准确率 / 精确率 / 召回率 + 引用精确率 / 覆盖率 / 编造率） | 通过（**只覆盖机制**——真实语料与真嵌入的评估待有 ✓） |

### 1.2 Plan.md 的阶段验收条目

| # | 条目 | 证据（可执行） | 结论 |
| ---- | ---- | -------------- | ---- |
| 1 | 用户能够导入课程资料 | `core/rag/loader.py` + `ingest_course_documents`（Day 27）；`examples/document_ingestion.py` | 通过 |
| 2 | 系统能够检索课程资料 | `VectorRetriever` + `MaterialSearch`（Day 29–30）；`examples/material_retrieval.py` | 通过 |
| 3 | 回答能够提供引用来源 | `CitationRegistry` + `CitationValidator` + **支撑门禁**（Day 31）；`examples/citation_evaluation.py` | 通过 |
| 4 | 用户能够使用 Direct Teaching | `DirectTeacher` + `TeachingOutput` + 评估用例（Day 33）；`examples/direct_teaching.py` | 通过 |
| 5 | 用户能够使用 Socratic Teaching | `SocraticTeacher` + 三阶段引导 + 模式切换 + 评估（Day 34）；`examples/socratic_teaching.py` | 通过 |
| 6 | Learning Session 能够持久化 | `LearningSessionRepository` + codec + 内存实现 + `migrations/0003_learning_sessions.sql`（**真实 PostgreSQL 18 上验证** ✓✓）；`tests/test_learning_session.py` | 通过 |
| 7 | Tutor 能够利用必要的学习者上下文 | `TutorService` + 上下文八段（问题 / 材料 / 目标 / 掌握度 / 进度 / 画像 / 历史 / 相关记忆 ✓✓）；`tests/test_tutor_memory.py`、`tests/test_tutor_e2e.py` | 通过 |

## 2. 交付物

| 交付物 | 位置 | 状态 |
| ---- | ---- | ---- |
| 课程资料摄取 | `core/rag/loader.py`、`core/application/ingestion.py` | 完成（ADR-0028） |
| 切分策略 | `core/rag/chunking.py` | 完成（ADR-0029） |
| 嵌入与向量检索 | `core/rag/embedding.py`、`core/rag/store.py`、`core/rag/retrieval.py` | 完成（ADR-0030） |
| 检索评估 | `core/rag/evaluation.py` | 完成（ADR-0031） |
| 引用模型与支撑门禁 | `core/rag/citation.py`、`core/application/grounding.py` | 完成（ADR-0012 / ADR-0033） |
| Tutor 上下文装配 | `core/application/tutor_context.py` | 完成（ADR-0034） |
| 直接教学模式 | `core/application/teaching.py` | 完成（ADR-0035） |
| 苏格拉底式教学 | `core/application/socratic.py` | 完成（ADR-0036） |
| 学习会话与持久化 | `core/learning/session.py`、`core/application/session.py`、`core/storage/`、`migrations/0003_learning_sessions.sql` | 完成（ADR-0037） |
| 掌握度接口 | `core/application/mastery.py` | 完成（ADR-0038） |
| 相关记忆召回 | `core/application/memory_retrieval.py` | 完成（ADR-0038） |
| AI Tutor v1 | `core/application/tutor.py` | 完成（ADR-0038） |
| 阶段量化目标 | 本文件 | 完成 |

## 3. 工程质量指标

| 指标 | 数值 | 说明 |
| ---- | ---- | ---- |
| 测试 | **1115 passed** | `uv run pytest`（含真实 PostgreSQL 的 pgvector 用例 ✓） |
| 静态检查 | ruff + mypy 全绿 | `make check`；mypy 覆盖 88 个源文件 ✓ |
| ADR | **38 篇** | `docs/architecture/decisions/`；Phase 2 新增 0034–0038（5 篇 ✓） |
| 可运行示例 | **34 个** | `examples/`，全部无凭证可跑 ✓ |
| 学习主题笔记 | 5 篇（Phase 2） | Day 32–36 ✓ |
| 课程资料持久化 | PostgreSQL schema ×3 | 已在真实 PostgreSQL 18 上验证 ✓✓ |

## 4. 这个阶段**没有**证明什么

**机制齐了不等于效果到了** ✓✓。RegulaTutor（arXiv:2610.13399）在 LongTutor 上的
实测给了个清醒的量级：

| 维度 | 带历史的提升 |
| ---- | ------------ |
| Evidence（证据找没找到） | **+13.2 分** ✓ |
| Diagnosis（据此的判断对不对） | **+11.6 分** ✓ |
| Teaching（教得好不好） | **+0.2 分** ✓✓ |

**「把上下文带对」与「教得好」之间隔着一条河** ✓✓——河的那边是 CAMM 式的证据解读
与教学策略（Phase 4 ✓）与基于练习的效果度量（Phase 3 ✓）✓✓。

因此本阶段**不声称**：

- 教学效果比不带上下文更好 ✓——**没有做这个实验** ✓；
- 上下文预算的分配是合理的 ✓——八段的分段优先级是**判断**，不是**结论** ✓；
- 记忆召回不漏 ✓——规则式召回靠**作用域**命中，写错作用域就漏 ✓；
- 掌握度是准的 ✓——`certainty` 恒为 `None`，量化模型在 Day 43 ✓✓。

## 5. 遗留问题

按项目约定，**阶段验收不单列未覆盖清单**——统一引用台账编号 ✓✓✓。
Phase 2（RAG）的遗留台账在 [`rag-engineering-review.md`](./rag-engineering-review.md) §4；
Phase 2（Tutor）的在 [`ai-tutor-review.md`](./ai-tutor-review.md) §4（R-1 ～ R-12）✓。

**Phase 2 未闭合、且需要 Phase 3/4 接手的**：

| 编号 | 问题 | 接手方 |
| ---- | ---- | ------ |
| **R-1** | 教学效果的量化提升没有度量 | Phase 3（练习与评估，Day 37–42）✓ |
| **R-2** | 上下文八段的预算分配没有依据 | Phase 3（真实会话长度）✓ |
| **R-3** | 记忆的写入时机未定 | Phase 4（自适应策略一起定）✓ |
| **R-5** | 相关性的判断只到规则层（没有 CAMM 解读） | Phase 4 ✓✓ |
| **R-7** | 掌握度没有量化 | Day 43（Mastery Model）✓✓ |
| **R-8** | 会话记录变大后的存储成本没量 | 真实使用 ✓ |

## 6. 结论

**Phase 2 通过** ✓✓——机制层面的七条验收全部有可执行的证据 ✓；第八条（依据学习者
情况调整教学）与「效果提升」两项**明确记为未达成**，并指明接手方 ✓✓✓。

Phase 3 的起点因此很明确：**把「教得好不好」变成可测量的** ✓✓。

## 相关文档

- [AI Tutor 与记忆回顾（Day 32–36）· Week 6 Review](ai-tutor-review.md)
- [RAG 工程回顾（Day 27–31）· Week 5 Review](rag-engineering-review.md)
- [Phase 1 阶段验收](phase-1-acceptance.md)、[Phase 0 阶段验收](phase-0-acceptance.md)
- [路线图](roadmap.md)、[MVP 定义](mvp.md)
- [ADR 索引](../architecture/decisions/README.md)
