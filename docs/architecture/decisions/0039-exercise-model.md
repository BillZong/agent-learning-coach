# ADR-0039: 练习——类型决定判定方式，考点映射带权重

- 状态：已接受
- 日期：2026-11-29

## 背景

Phase 3（Practice & Assessment）的第一件事是**练习的数据模型**。Plan.md 的 Day 37
列了八项：研究 Assessment Design、研究练习题类型、研究 Rubric 基础、定义 Exercise、
定义 Exercise Type、定义 Difficulty、定义 Exercise Knowledge Mapping、建立
Exercise Schema ✓。

**仓库里已经有一个「题目」**——`core.learning.diagnosis.DiagnosticExercise`
（Day 21/22 的诊断题）✓。第一天要回答的第一个问题因此不是「怎么设计」，而是
「**它和诊断题是一回事吗**」 ✓✓。

**不是一回事** ✓：

| | 诊断题 | 练习 |
| -- | ------ | ---- |
| 目的 | 判定「会不会」 | 练习 + 评估 + 计入掌握度 |
| 判定 | 二元（对 / 错 / 无法判定）✓ | rubric 分项评分（Day 39–40 ✓） |
| 考点 | **可空**（映射缺失是一等状态，ADR-0023 ✓） | **必填** ✓ |
| 身份 | 值对象 ✓ | 实体（有 id、有课程归属 ✓） |

**研究**

1. **Knowledge component 映射**（教育测量的经典做法 ✓）：一道题可以属于多个
   knowledge component，**权重表达「这道题的分各归谁」** ✓✓。N:M 是常态而不是
   例外 ✓。
2. **Rubric 的结构分类**（arXiv:2606.08625 的综述 ✓）：holistic（整体一个判断）/
   analytic（分解成独立维度，可诊断）/ atomic（每条是一个最小二元命题）✓✓；
   另有**评估层级**（output-level / process-level）✓——process-level 的价值在于
   能发现「答案对但推理错」✓✓。**Rubric 的实现留给 Day 40** ✓，今天只取它的
   四条属性（explicit / structured / decomposable / verifiable）作为设计约束 ✓。
3. **练习类型的惯例**（ITS 领域 ✓）：选择 / 填空 / 简答 / 编程 / 开放 ✓✓。

## 决策

### 1. 四种类型：**类型的差别是「谁来判」的差别**

| 类型 | 判定方式 | 专属字段 |
| ---- | -------- | -------- |
| `choice` 选择题 | **完全自动** ✓ | 选项 + 正确选项 ✓ |
| `short_answer` 简答题 | 文本匹配，匹配不了要判官 ✓ | 参考答案 ✓ |
| `code` 编程题 | **跑测试** ✓ | 语言 + 代码骨架 ✓ |
| `open` 开放题 | 判官 + rubric ✓✓ | 无 ✓ |

**类型是必填字段** ✓，不是可选标签 ✓——它决定了提交形态、判定方式与反馈粒度 ✓✓。

### 2. 考点映射**带权重**，且权重之和为 1

`KnowledgeMapping(point_id, weight, rationale)` ✓✓。

- **权重是「这道题的分有多少归这个点」** ✓✓——它**不是**「这个点有多重要」
  （后者属于知识结构 ✓）；
- **权重之和为 1** ✓✓——否则「这道题的分」无从分配 ✓（容差 1e-6 ✓：浮点相加
  不等于 1 是常事 ✓）；
- **`rationale` 让题目可被审阅** ✓✓——「为什么用这道题考这个点」有答案 ✓。

### 3. 练习**必须有考点**

诊断题允许「不知道考哪个点」（外部题库、历史题、跨课程题 ✓✓），因为诊断要覆盖
这种情况 ✓（ADR-0023 ✓）；但**练习是为掌握度服务的**——没有考点的练习对掌握度
没有贡献 ✓✓，因此**至少一个映射** ✓。

### 4. 类型专属字段不能越界——矛盾在构造期就被拒绝

选择题不能带参考答案 ✓；开放题不能有标准答案 ✓；非编程题不能带语言与代码骨架
✓✓。理由是 ADR-0015 的同一条：**同一个事实有两个地方就会不一致** ✓✓——选择题的
答案在 `correct_choices` 里，就不该再有一份 `expected_answer` ✓。

### 5. 难度是**题目的属性**，且**词表只有一份**

难度是题目的属性，不是知识点的属性 ✓（ADR-0017 已决定难度不建模为目标约束 ✓）。
`Difficulty` 定义在**新的练习模块**里，**诊断题与生成器都改用它** ✓✓——仓库里
原本有两份难度词表（`diagnosis._EXERCISE_DIFFICULTIES` 与
`generation.ExerciseDifficulty` ✓✓），现在合并成一份 ✓。

### 6. 存储：**payload 为准，列是查询投影**

沿用 Day 25 的基线 ✓✓：

- `exercises` 表：身份（`id`）+ 跨聚合引用（`course_id`，带外键 ✓）+ **内层列表**
  用 JSONB（`knowledge` / `choices` / `correct_choices` ✓✓——与 0002 的
  `course_documents.point_ids` 同一个理由 ✓）+ `payload`（带 `schema_version` ✓）；
- **没有 `exercise_knowledge` 表** ✓——考点映射是练习的**内层形状**（随练习整体
  替换，没有独立生命周期 ✓），不是跨聚合引用 ✓✓；
- **代价**：「哪些练习考这个知识点」只能扫表过滤 ✓——量大了要加 GIN 索引 ✓
  （0002 的 `point_ids` 也是同样处境 ✓）。

**仓储与诊断题仓储分开** ✓✓：`DiagnosticExerciseRepository`（诊断题 ✓）与
`ExerciseRepository`（练习 ✓）——两者的生命周期与用途都不同 ✓。

### 7. 解码时**重跑领域层不变量**

`Exercise.from_dict` 走构造期校验 ✓✓——权重不等于 1 的负载**解码不出来** ✓✓
（ADR-0026 的硬要求 ✓✓）。

## 后果

- 好处：**四种类型各归其位** ✓；**一道题多个考点**且权重明确 ✓；**矛盾在构造期
  暴露** ✓；**能落库能取回** ✓✓；**难度词表只剩一份** ✓。
- 代价：**题型专属字段用可选字段表达** ✓——`Exercise` 有几个字段对某些类型恒为空
  ✓✓。替代方案是每种类型一个类（4 个类 + 4 套 codec + 4 套仓储方法 ✗✗）——
  换来的是「类型与字段在类型上就不可能越界」✓✓。本项目选了**构造期校验** ✓，
  与 `DiagnosticExercise` 的既有做法一致 ✓✓。
- 代价：**「按知识点查练习」没有索引** ✓——见上 ✓。
- 边界：**没有「题目状态」**（草稿 / 发布 / 弃用）✓——Day 38 生成时一次定稿 ✓；
  「练习任务管理」属 Phase 3 的后续主题 ✓。
- 边界：**rubric 未实现** ✓——Day 40 ✓；**判定方式未实现** ✓——Day 39–40 ✓。
- 边界：**题目 id 的推导规则未定** ✓——Day 38 生成时定 ✓（诊断题用的是
  `ex-{point_id}` ✓✓，但那是诊断题的约定 ✓）。

## 补充说明（2026-11-29）

实现中确认的事实：

1. **难度词表原本有两份** ✓✓——`diagnosis._EXERCISE_DIFFICULTIES` 与
   `generation.ExerciseDifficulty` ✓✓。合并成 `exercise.Difficulty` ✓✓，
   `generation.ExerciseDifficulty` 这个名字**消失** ✓（不留别名 ✓）。
2. **诊断题的仓储改名** ✓✓——`ExerciseRepository` → `DiagnosticExerciseRepository`
   ✓✓（连带 `InMemoryExerciseRepository` ✓ 与 codec 函数名 ✓✓），
   因为 `Exercise` 这个名字归练习了 ✓✓。
3. **PostgreSQL schema 在真实 PostgreSQL 18 上验证** ✓✓：四条迁移依次执行成功 ✓、
   非法的 `type` 被 CHECK 拒掉 ✓、`payload` 与列不一致被拒掉 ✓✓。

接入说明见 [`docs/engineering/domain.md`](../../engineering/domain.md) §4.11。
学习笔记见 [`docs/learning/topics/37-exercise-design.md`](../../learning/topics/37-exercise-design.md)。
