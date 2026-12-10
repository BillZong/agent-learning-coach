# Topic: 练习与评估并进旅程

> Day 86 ｜ Phase 5 · Productization & Delivery ｜ 主教材：—（本阶段无主教材章节） ｜ 外部参考：— ｜ 状态：已完成

## 1. Engineering Question

首页的旅程只管「诊断 → 计划」两步，而且**排好计划就让位**。可练习与评估只发生在计划之后——它们原来只住在会话页，而且**得先「开始会话」**（建记录、教练答一句，全是副作用）。怎么让「练一道 → 看评估」也在首页内做完，又不把「现在该做什么」拆成两处？

## 2. Primary Reading

- 本项目 [ADR-0090](../../architecture/decisions/0090-ui-journey-practice.md)：练习与评估并进旅程——旅程常驻四步（取代 ADR-0089 §1 的「排完让位」）；
- 本项目 [ADR-0089](../../architecture/decisions/0089-ui-journey.md)：旅程的前两步；
- 本项目 [ADR-0027](../../architecture/decisions/0027-application-services.md)：提交 → 评估 → 证据 → 进度是一次服务端动作；
- 本项目 [ADR-0018](../../architecture/decisions/0018-learning-progress.md)：进度的迁移表（答对才回写）；
- 本项目 [ADR-0079](../../architecture/decisions/0079-exercise-generation-entry.md)：练习的生成入口——题型与难度由调用方定；
- 本项目 [ADR-0063](../../architecture/decisions/0063-learning-interaction.md)：答案不外泄。

## 3. Cross References

| 来源 | 核心观点 | 与本轮的关系 |
| --- | --- | --- |
| [ADR-0087](../../architecture/decisions/0087-ui-home-station.md) | 六段导轨是状态的唯一读法 | 旅程只加动作，**不另造一条状态线** |
| [ADR-0015](../../architecture/decisions/0015-learning-domain-boundaries.md) | 同一个事实不放两处 | 「下一个单元」只在第三步说；掌握度只在导轨与「知识点」段 |
| [ADR-0027](../../architecture/decisions/0027-application-services.md) | 提交 → 评估 → 证据 → 进度是一步 | 第 3 步提交一次，第 4 步看结论——不在页面里拼两步 |
| [ADR-0079](../../architecture/decisions/0079-exercise-generation-entry.md) | 题型与难度由调用方定 | 界面选 `choice` + `basic`：判定确定，mock 下也产证据 |
| [ADR-0081](../../architecture/decisions/0081-review-link-and-params.md) | 会话有副作用，不自动开始 | 第三步只给链接；练习与提交**不建会话** |
| [ADR-0023](../../architecture/decisions/0023-diagnostic-assessment.md) | 「不知道」不是 0 | 判不了没有分数；没有证据就说「还没有练习证据」 |
| [ADR-0018](../../architecture/decisions/0018-learning-progress.md) | 答对才回写进度 | 答错也留证据与掌握度估计——**证据不等于学会** |
| [ADR-0062](../../architecture/decisions/0062-learning-ui.md) | 界面只用公开端点 | 复用 `POST /exercises/generate` 与 `POST /submissions` |

## 4. Compare and Challenge

**「练习与评估」是一件动作还是两件？** 服务端是一次：`POST /submissions` 里依次做提交、判定、记证据、回写进度。界面上把它们摆成第 3 步（出题、作答、提交）与第 4 步（看结论）不是拆两次请求，而是**把「做」与「看」分开**——导轨的「练习」「评估」两段本来也是两个判据（有证据 / 有估计）。

**为什么练「下一个还没学会的单元」？** 计划是学习者的承诺（ADR-0024/0025），下一步就是那个点；从看板拿 `next_step` 也就不必让人手抄标识（ADR-0081）。答对它，进度回写、下一步前移——闭环在首页合上。

**为什么不用会话页那套？** 会话页要先建会话，是为「教与问」准备的；练习与评估不需要会话，也就不该背它的副作用。

**答案不外泄怎么保证？** 出题的响应里本来就没有正确选项（ADR-0063），页面只渲染选项文字；判定只发生在服务端。

## 5. Engineering Practice

- 旅程 HTML 从两个 `<li>` 长成四个；前两步在「有计划」时收成一行摘要（`#journey-plan`），后两步出现。
- 第 3 步拿 `lastBoard.next_step` 出题：`POST /exercises/generate`（`course_id` + `point_ids` + `type=choice` + `difficulty=basic`）；选项用单选，提交前按钮禁用。
- 提交 `POST /submissions` 后把反馈存进会话级变量，再 `loadStation()` 刷新看板——第 4 步重画这次结论，导轨与「知识点」段跟着更新。
- 换目标时把出题与评估清掉（它们只属于那个目标）；`#start-link`（去会话页学它）仍然只带学习者与课程。
- 判定词表与反馈渲染统一到 `app.js`（`GRADING_LABELS` / `renderFeedback`），会话页那份「对了 / 不对」删掉。
- 选项与评估的样式从会话页的内联 `<style>` 搬进 `app.css`——两页共用一份。

## 6. Reflection

一件动作在服务端是一步，在界面上可以摆成「做」与「看」两步——**关键是别让两步各请求一次、也别让两处各说一遍同一个事实**。另外，「旅程排完让位」这条规则本身没有错，错在它的前提（旅程只管起步）；前提一变，规则要跟着改，并且**在上一条 ADR 里标出被取代**，别让读者拿旧规则当现状。

## 7. Output

- 界面：`ui/index.html`（旅程四步）、`ui/session.html`（共用渲染）、`ui/assets/app.js`、`ui/assets/app.css`。
- 测试：`tests/test_ui_browser.py` 新增五条、改三条（排完计划不让位、摘要文案、首页一屏改看第三步）。
- 文档：[ADR-0090](../../architecture/decisions/0090-ui-journey-practice.md)、ADR-0089 §1 标注被取代、[`ui-plan.md`](../../product/ui-plan.md) §8、[`current-work.md`](../../product/current-work.md) §1、[`domain.md`](../../engineering/domain.md) §4.57。
