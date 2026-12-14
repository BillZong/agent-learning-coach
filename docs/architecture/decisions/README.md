# ADR 索引

本目录存放架构决策记录（Architecture Decision Records），文件名格式：`NNNN-简短标题.md`。

模板：

```markdown
# ADR-NNNN: 标题

- 状态：提议 / 已接受 / 已废弃
- 日期：YYYY-MM-DD

## 背景

## 决策

## 后果
```

| ADR | 标题 | 状态 |
| --- | ---- | ---- |
| [0001](0001-init-architecture.md) | 初始架构 | 已接受 |
| [0002](0002-llm-client-protocol.md) | LLM Client 协议 | 已接受 |
| [0003](0003-tool-system.md) | 工具系统 | 已接受 |
| [0004](0004-mcp-integration.md) | MCP 集成 | 已接受 |
| [0005](0005-agent-loop.md) | Agent Loop | 已接受 |
| [0006](0006-execution-context-and-cost-control.md) | 执行上下文与成本控制 | 已接受 |
| [0007](0007-tool-permission-and-sandbox-boundary.md) | 工具权限与沙箱边界 | 已接受 |
| [0008](0008-context-storage-and-presentation.md) | 上下文存储与展示 | 已接受 |
| [0009](0009-session-persistence-and-hitl.md) | 会话持久化与 HITL | 已接受 |
| [0010](0010-long-term-memory-admission-and-overwrite.md) | 长期记忆准入与覆盖 | 已接受 |
| [0011](0011-rag-pipeline-and-vector-store.md) | RAG 流水线与向量存储 | 已接受 |
| [0012](0012-tool-callbacks-citation-and-hitl.md) | 工具回调、Citation 与 HITL | 已接受 |
| [0013](0013-planning-and-reflection.md) | 计划与反思 | 已接受 |
| [0014](0014-observability-and-evaluation.md) | 可观测性与评估的边界 | 已接受 |
| [0015](0015-learning-domain-boundaries.md) | 学习领域三聚合边界 | 已接受 |
| [0016](0016-knowledge-representation.md) | 知识表示 | 已接受 |
| [0017](0017-learning-goal-modeling.md) | 学习目标的建模 | 已接受 |
| [0018](0018-learning-progress.md) | 学习进度 | 已接受 |
| [0019](0019-domain-review.md) | 领域模型评审（Phase 1 收口） | 已接受 |
| [0020](0020-diagnostic-assessment.md) | 诊断——判定、准入条件与与进度的衔接 | 已接受 |
| [0021](0021-structured-generation.md) | 诊断题生成——两层校验、拦截与重试 | 已接受 |
| [0022](0022-structured-errors.md) | 结构化错误——原始错误是事实依据，摘要是理解入口 | 已接受 |
| [0023](0023-diagnostic-assessment.md) | 诊断评估——映射、汇总与降级 | 已接受 |
| [0024](0024-learning-planning.md) | 学习计划——粒度、范围与时间约束 | 已接受 |
| [0025](0025-plan-versioning.md) | 计划版本——修订与全新计划、查询规则与生成依据 | 已接受 |
| [0026](0026-persistence-baseline.md) | 持久化基线——形状、乐观锁与存储粒度 | 已接受 |
| [0027](0027-application-services.md) | 应用层用例编排——顺序、冲突与写边界 | 已接受 |
| [0028](0028-document-ingestion.md) | 课程文档摄取——格式、部分成功与幂等 | 已接受 |
| [0029](0029-chunking-strategy.md) | 切分策略——按材料类型选，以及参数如何被测试锁定 | 已接受 |
| [0030](0030-retrieval-filtering-and-index.md) | 检索过滤、top-k 与阈值的归属、索引方案的选择 | 已接受 |
| [0031](0031-retrieval-evaluation.md) | 检索评估——评估集、命中率与召回、据此调整检索 | 已接受 |
| [0032](0032-reranking-and-query-rewriting.md) | 重排、查询改写与多路召回——研究过了，现在不做 | 已接受 |
| [0033](0033-citation-grounding-gate.md) | 引用支撑的处置——门禁放在应用层，评估用词面口径 | 已接受 |
| [0034](0034-tutor-context-priority.md) | Tutor 上下文——分段、优先级与「先丢整段」的取舍 | 已接受 |
| [0035](0035-direct-teaching.md) | 直接教学模式——结构化输出、worked example 与渐进式支持 | 已接受 |
| [0036](0036-socratic-guidance.md) | 苏格拉底式教学——引导的三阶段与模式切换 | 已接受 |
| [0037](0037-learning-session.md) | 学习会话——与运行会话分开，逐条记录，分开装载 | 已接受 |
| [0038](0038-learner-context-integration.md) | 学习者上下文的接入——有界的记忆视图、掌握度接口、历史装载 | 已接受 |
| [0039](0039-exercise-model.md) | 练习——类型决定判定方式，考点映射带权重 | 已接受 |
| [0040](0040-exercise-generation.md) | 练习生成——类型与考点由调用方给，质量闸拦住「废题」 | 已接受 |
| [0041](0041-practice-trigger.md) | 练习的触发——学习者发起时出一道题，任务与题目分开 | 已接受 |
| [0042](0042-submission-modeling.md) | 提交——一次作答一条记录，重复提交按「有没有新信息」处理 | 已接受 |
| [0043](0043-rubric-design.md) | 评分标准——维度带权重指向知识点，规则评分完全确定性 | 已接受 |
| [0044](0044-llm-as-a-judge.md) | LLM 判官——档位封闭、依据逐字、分歧要记下来 | 已接受 |
| [0045](0045-learning-evidence.md) | 学习证据——某个知识点上的事实，掌握度是对它的解读 | 已接受 |
| [0046](0046-mastery-model.md) | 掌握度模型——从证据现算的后验，一次作答不足以定论 | 已接受 |
| [0047](0047-confidence-estimation.md) | 置信度估计——同一个后验的两个数：均值是掌握度，散布是置信度 | 已接受 |
| [0048](0048-weakness-detection.md) | 薄弱点识别——紧急度排序与根因优先，每条判断都要能解释 | 已接受 |
| [0049](0049-assessment-evaluation.md) | 评估回顾与收口——两套期望、两个方向，以及评估结果回写进度 | 已接受 |
| [0050](0050-knowledge-dependency.md) | 知识依赖分析——三个查询，一个共享的检查 | 已接受 |
| [0051](0051-learning-path.md) | 学习路径——依赖是硬约束，需要程度是软目标，关键路径是时间约束的下界 | 已接受 |
| [0052](0052-weakness-analysis.md) | 弱点分析——前置不足就是缺口，先补地基 | 已接受 |
| [0053](0053-plan-adaptation.md) | 计划自适应——插入、改理由、重排，并说清为什么调 | 已接受 |
| [0054](0054-plan-versioning-review.md) | 计划版本化核对——Day 25 做的哪些还缺 | 已接受 |
| [0055](0055-review-scheduling.md) | 复习调度——间隔从历史里长出来，复习是提取练习 | 已接受 |
| [0056](0056-learning-reflection.md) | 学习复盘——摆事实、说依据、给下一步，不宣称「效果」 | 已接受 |
| [0057](0057-adaptation-policy.md) | 自适应策略——触发、约束与人工确认边界 | 已接受 |
| [0058](0058-explainability.md) | 可解释性——解释只能从决策派生，而且要能被核对 | 已接受 |
| [0059](0059-e2e-validation.md) | 端到端验证——闭环第一次整条跑通，四个核心流程问题 | 已接受 |
| [0060](0060-api-design.md) | API 层——薄翻译层、FastAPI、统一错误响应 | 已接受 |
| [0061](0061-async-task-api.md) | 异步任务——事件是唯一权威、确认要有对象、SSE 自己收尾 | 已接受 |
| [0062](0062-learning-ui.md) | 界面——静态页、原生脚本、界面就是 API 的真客户端 | 已接受 |
| [0063](0063-learning-interaction.md) | 学习交互——会话、练习、反馈与「答案不外泄」 | 已接受 |
| [0064](0064-dashboard.md) | 学习看板--一屏读完,并且先说下一步 | 已接受 |
| [0065](0065-agent-evaluation.md) | Agent 评估--按套件分组,轨迹可断言,结果可验证 | 已接受 |
| [0066](0066-learning-evaluation.md) | 学习评估--先把口径定下来 | 已接受 |
| [0067](0067-reliability-testing.md) | 可靠性--把故障注入进去,再决定还缺什么 | 已接受 |
| [0068](0068-security-review.md) | 安全评审--把威胁模型写下来,再把剩余风险记进台账 | 已接受 |
| [0069](0069-delivery-docs-and-demo.md) | 交付收口--能跑起来才算交付 | 已接受 |
| [0070](0070-api-authentication.md) | API 认证--凭证跟着学习者走 | 已接受 |
| [0071](0071-sql-adapter.md) | SQL 适配器--同一套仓储契约,两种实现,答案必须一样 | 已接受 |
| [0072](0072-review-history-persistence.md) | 复习记录--历史要存下来,间隔才算得出来 | 已接受 |
| [0073](0073-due-reviews-into-adaptation.md) | 到期复习接进自适应--触发要问出来,不是塞进来 | 已接受 |
| [0074](0074-dashboard-due-reviews.md) | 看板接上到期复习--事实进屏幕,顺序不进屏幕 | 已接受 |
| [0075](0075-ui-credentials.md) | 界面带上凭证--ADR-0070 欠下的那笔账 | 已接受 |
| [0076](0076-ui-in-ci.md) | 界面进 CI--用真浏览器点 | 已接受 |
| [0077](0077-login-and-conversation-access.md) | 登录界面--一把密钥就能回到自己的学习者 | 已接受 |
| [0078](0078-technical-summary.md) | 技术总结--先读这一篇 | 已接受 |
| [0079](0079-exercise-generation-entry.md) | 练习的生成入口--机制有、端点无的那一条 | 已接受 |
| [0080](0080-docs-links-and-claims.md) | 文档的链接与说法--不给会过期的承诺 | 已接受 |
| [0081](0081-review-link-and-params.md) | 看板上的复习要能直接开始 | 已接受 |
| [0082](0082-seed-demo.md) | 一键造一个能看的学习者 | 已接受 |
| [0083](0083-review-in-plan.md) | 复习任务排进计划--到期的事先做 | 已接受 |
| [0084](0084-docker-linux-validation.md) | 部署真的用上数据库--并且在 Linux 上验 | 已接受 |
| [0085](0085-ui-context-and-assets.md) | 界面页面之间要带上下文--还有升级之后别拿旧 JS 配新页面 | 已接受 |
| [0086](0086-docs-index-and-layered-core.md) | 文档的入口层与分层主线--还有界面改造先出方案 | 已接受 |
| [0087](0087-ui-home-station.md) | 首页学习台--身份只问一次、闭环连成一条线 | 已接受 |
| [0088](0088-ui-context-bar.md) | 五页的只读上下文条--身份不再问第二遍 | 已接受 |
| [0089](0089-ui-journey.md) | 诊断与计划并进旅程--首页内走完两步 | 已接受 |
| [0090](0090-ui-journey-practice.md) | 练习与评估并进旅程--旅程常驻四步 | 已接受 |
| [0091](0091-submission-authentication.md) | 提交作答要有凭证--补上 ADR-0070 漏掉的那一条 | 已接受 |
| [0092](0092-learner-scoped-endpoints.md) | 学习者作用域的端点都要凭证--同类漏项一起补齐 | 已接受 |
| [0093](0093-task-ownership.md) | 任务的归属规则--任务归它的「主体」的主人 | 已接受 |
| [0094](0094-api-protection-matrix.md) | 端点保护范围总表--有意留开的也要写下来 | 已接受 |
| [0095](0095-event-tickets.md) | 事件流凭票开--把 `EventSource` 还回来 | 已接受 |
| [0096](0096-stateless-tickets.md) | 票据改成无状态签名票--多 worker 也能用 | 已接受 |
| [0097](0097-ticket-rotation.md) | 票据密钥的轮换--换一把，旧的在宽限期内还认 | 已接受 |
| [0098](0098-ticket-expiry.md) | 旧密钥到点自动作废--「记得删掉」那一步不再是安全步骤 | 已接受 |
| [0099](0099-dashboard-time-dimension.md) | 看板的时间维度--掌握度曲线现算，不加存储 | 已接受 |
| [0100](0100-degradation-policy.md) | 降级的处置策略——三条底线、补题是显式动作、报告要到眼前 | 已接受 |
| [0101](0101-one-plan-line-per-goal.md) | 一个目标一条计划线——「换路径」是修订，不是新线 | 已接受 |
| [0102](0102-confirmation-fingerprint.md) | 确认绑定指纹——「你同意的是哪一版」 | 已接受 |
| [0103](0103-schema-migration-path.md) | schema 升级有路径--版本表与迁移执行器 | 已接受 |
| [0104](0104-socratic-teaching-wired.md) | 苏格拉底式教学接进产品--那个被收掉的选项回来了 | 已接受 |
| [0105](0105-socratic-round-adjustment.md) | 苏格拉底式听完怎么调整--一轮是「问、听、调」 | 已接受 |
