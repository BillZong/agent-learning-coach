# Topic: Exercise Design

> Day 37 ｜ Phase 3 · Practice & Assessment ｜ 主教材：—（本阶段无主教材章节） ｜ 外部参考：Knowledge component 映射（教育测量的经典做法：一道题可属于多个 KC，权重表达「分各归谁」）；arXiv:2606.08625《From Holistic Evaluation to Structured Criteria》（rubric 的结构分类：holistic / analytic / atomic；评估层级：output-level / process-level；rubric 的四条属性：explicit / structured / decomposable / verifiable） ｜ 状态：已完成

## 1. Engineering Question

练习类型（选择 / 问答 / 编码 / 开放）如何定义？题目结构需要哪些必填字段？

## 2. Primary Reading

- Book: —（本阶段无主教材章节）
- Chapter / Section: —
- 核心观点：
  - **KC 映射是 N:M，不是 1:N** ✓✓——一道题考多个知识点是常态 ✓。
  - **权重表达「这道题的分各归谁」** ✓✓——它是**贡献比例**，不是「这个点有
    多重要」 ✓（后者属于知识结构 ✓）。
  - **rubric 的结构分类**：holistic（整体一个判断）/ analytic（分解成独立维度，
    可诊断）/ atomic（每条一个最小二元命题）✓✓；**评估层级**分 output-level 与
    process-level ✓✓——后者能发现「答案对但推理错」 ✓。
  - **rubric 的四条属性**：explicit / structured / decomposable / verifiable ✓。

## 3. Cross References

| 来源 | 核心观点 | 与本项目的关系 |
|---|---|---|
| 教育测量的 KC 映射 | 一道题 → 多个 knowledge component，带权重 | 直接支撑 `KnowledgeMapping` 的形状与「权重之和为 1」 ✓✓ |
| arXiv:2606.08625（rubric 综述） | holistic / analytic / atomic；output / process 层级 | 约束了「练习要有可分解的考点映射」 ✓✓；**实现留给 Day 40** ✓ |
| 本项目 ADR-0023 | 映射缺失必须可表达（诊断题） | 解释了**为什么诊断题允许无考点、而练习不允许** ✓✓ |
| 本项目 ADR-0026 | 写入路径复用领域层不变量；解码时重跑校验 | 练习的 codec 走构造期校验 ✓✓ |
| 本项目 ADR-0028 | 身份与外键用列、内层形状用 JSONB | 考点映射留在 JSONB，不另立表 ✓✓ |
| 本项目 ADR-0015 | 同一个事实只有一个地方 | 类型专属字段不能越界 ✓✓ |
| 本项目 ADR-0017 | 难度不建模为目标约束 | 难度是**题目**的属性 ✓ |
| 本项目 ADR-0021 | 不合格题目不外流 | 练习只增不改 ✓ |

## 4. Compare and Challenge

- **不同资料有哪些一致观点？**
  题目要有**明确、可分解、可验证**的判定依据 ✓；KC 映射是 N:M ✓；难度是题目
  属性 ✓。
- **哪些观点存在分歧？**
  - **练习要不要有「状态」**。多数题库有（草稿 / 发布 / 弃用）✓；本项目**不做**
    ✓✓——生成一次定稿 ✓（Day 21 的「不合格题目不外流」已经承担了筛选 ✓✓）。
  - **权重要不要归一**。有的系统用任意正数再归一 ✓；本项目**要求加起来是 1**
    ✓✓——省掉一步归一，也省掉「归一后权重变了」的困惑 ✓。
- **分歧来自应用场景、设计目标还是技术演进？**
  主要来自**阶段** ✓：本项目还没有「题目审核」这个角色 ✓✓。
- **哪些结论缺少充分证据？**
  - **四种类型够不够** ✓——真实教学可能需要「填空」「判断」「多选」✓✓；
  - **process-level 评估值不值得做** ✓——Day 40 的 rubric 设计时要决定 ✓；
  - **权重之和为 1 是否过严** ✓——「主要考 A、顺带看 B」有时就是 0.6/0.4 ✓✓，
    但「主要考 A、顺便提一句 B」用 1.0/0.05 就表达不了 ✓✓。
- **哪些观点不适用于当前项目？**
  - **atomic rubric 的自动生成** ✓——需要大规模标注 ✓；
  - **题目难度的人众标定** ✓——需要真实学习者 ✓。

## 5. Engineering Practice

- **实现了什么？**
  - **`core/learning/exercise.py`**（新增）：`Exercise`（实体）+ `ExerciseType`
    （choice / short_answer / code / open ✓）+ `Difficulty`（basic / intermediate /
    advanced ✓）+ `ExerciseChoice` + `KnowledgeMapping`（带权重与理由 ✓）✓✓。
  - **类型与字段一致性**（构造期拒绝 ✓）：选择题要有选项与正确选项 ✓；正确选项
    必须在选项里 ✓；选项标识不重复 ✓；**只有选择题能有选项** ✓；**只有编程题能
    有语言与代码骨架** ✓；简答题要有参考答案 ✓；**开放题不能有标准答案** ✓；
    **选择题不能有参考答案** ✓✓。
  - **考点映射规则**：至少一个 ✓✓；同一��不重复映射 ✓；权重在 (0, 1] ✓；
    **权重之和为 1**（容差 1e-6 ✓）✓✓。
  - **难度词表合并** ✓✓：`diagnosis._EXERCISE_DIFFICULTIES` 与
    `generation.ExerciseDifficulty` 两份并成 `exercise.Difficulty` 一份 ✓✓。
  - **存储**：`ExerciseRepository`（协议：load / save / list_for_point /
    list_for_course ✓）+ codec + 内存实现 ✓；诊断题仓储改名
    `DiagnosticExerciseRepository` ✓✓（连带内存实现与 codec 函数名 ✓）。
  - **`migrations/0004_exercises.sql`**（新增）：**已在真实 PostgreSQL 18 上验证**
    （四条迁移依次执行 ✓、非法的 type 被拒 ✓、payload 与列不一致被拒 ✓✓）。
  - **测试**：`tests/test_learning_exercise.py`（27 个）。
  - **示例**：`examples/exercise_design.py`（新增，五段演示）。
  - **文档**：ADR-0039、ADR 索引、`domain.md` §4.11、roadmap、Topic 37、Day 37。
- **为什么这样设计？**
  - **类型的差别是「谁来判」的差别** ✓✓——所以类型是必填，不是标签 ✓；
  - **练习必须有考点** ✓——诊断题允许无考点是因为要覆盖外部题库 ✓✓，而练习是
    为掌握度服务的 ✓✓；
  - **矛盾在构造期拒绝** ✓——落库前就拦住 ✓✓（ADR-0021 的思路 ✓）；
  - **映射留在 JSONB** ✓——它是**内层形状**（随练习整体替换 ✓），不是跨聚合引用
    ✓✓（与 0002 的 `point_ids` 同一个理由 ✓）；
  - **难度词表合并** ✓——同一个概念两份词表迟早会漂移 ✓✓。
- **有哪些替代方案？**
  | 替代方案 | 结果 |
  | -------- | ---- |
  | 每种类型一个类（4 个类） | 类型上不可能越界 ✓，但要多 4 套 codec / 仓储方法 ✗✗ |
  | 练习复用诊断题 | 判定方式（二元 vs rubric）根本不同 ✗✗ |
  | 允许练习没有考点 | 它对掌握度没有贡献，却能进库 ✓——粒度不一致 ✗ |
  | 权重任意正数、事后归一 | 少一步约束，多一处困惑 ✗ |
  | 考点映射单独成表 | 能建外键 ✓，但映射是内层形状 ✗（且与 payload 双写 ✗✗） |
  | 题目带状态（草稿 / 发布） | 需要审核流程 ✓，本阶段没有这个角色 ✗ |
- **测试结果如何？**
  - `tests/test_learning_exercise.py`：27 个用例（九类类型一致性 ×2、四个映射规则、
    字典往返 ×2、**解码重跑不变量** ×3、仓储 ×4、难度词表共用 ×1）。
  - 全量：**1143 passed**（+27）；`ruff` / `mypy` 全绿；三十五个示例跑通。
- **实践结果是否支持阅读材料中的观点？**
  支持：**KC 映射是 N:M** ✓✓——实现时「一道题 60% 考闭包、40% 考作用域」很自然
  ✓；**rubric 的可分解性要求** ✓——考点映射就是它的前提 ✓✓。
  **修正**一条：原以为「题型用可选字段表达就够」✓✓；实际上**可选字段必须配构造期
  一致性校验**，否则就会出现「开放题带着标准答案」这种自相矛盾的题目 ✓✓——**类型
  系统表达不了的约束，得在构造期补上** ✓✓。

## 6. Reflection

1. **今天最重要的知识是什么？**
   **类型的差别不是外观差别，是「谁来判」的差别** ✓✓。选择 / 简答 / 编程 / 开放
   四类的真正分界在**判定方式**上 ✓——这决定了提交形态、判定路径与反馈粒度 ✓✓。
   一旦这样看，「类型该有哪些专属字段」就不再是随手定的了 ✓✓。
2. **哪个观点改变或修正了原来的理解？**
   原以为「诊断题就是题」✓——把两者放在一起才发现**判定模型不同**（二元 vs
   rubric）✓✓，因此它们该是**两个模型**而不是一个模型的两种用法 ✓✓。
   另外：**难度词表在仓库里有两份** ✓✓——这个重复是没人注意到的 ✓（直到要新建
   练习模型时才撞上 ✓✓）。
3. **当前实现还有哪些局限？**
   - **题型只有四种** ✓——真实教学还需要填空 / 判断 / 多选 ✓✓；
   - **没有题目状态** ✓——生成即定稿 ✓；
   - **按知识点查题没有索引** ✓——要扫表 ✓；
   - **权重之和为 1 可能过严** ✓✓；
   - **rubric 与判定方式都还没做** ✓——Day 39–40 ✓✓；
   - **题目 id 的推导规则未定** ✓——Day 38 ✓。

## 7. Output

- Code / PR: `core/learning/exercise.py`（新增）；
  `core/learning/diagnosis.py`、`core/learning/generation.py`、
  `core/storage/`（协议 + codec + 内存实现 + 改名）、`migrations/0004_exercises.sql`
- Tests: `tests/test_learning_exercise.py`（27）；全量 1143 passed
- ADR: [ADR-0039](../../architecture/decisions/0039-exercise-model.md)
- Article Notes: [domain.md](../../engineering/domain.md) §4.11
- Unresolved Questions:
  - 题型是否要加填空 / 判断 / 多选（真实教学）
  - 题目要不要有状态（草稿 / 发布）与审核流程
  - 题目 id 怎么推导（Day 38）
  - 权重之和为 1 是否过严（「顺便提一句」怎么表达）
  - 按知识点查题要不要加 GIN 索引（量大了再说）
  - rubric 的结构与评估层级（Day 40；process-level 要不要做）
