# Topic: 首页学习台

> Day 83 ｜ Phase 5 · Productization & Delivery ｜ 主教材：—（本阶段无主教材章节） ｜ 外部参考：— ｜ 状态：已完成

## 1. Engineering Question

界面有六页，每页各问一次身份、各挂一张全量导航——怎么在**不新增端点**的前提下，让学习者一屏看清整个闭环？

## 2. Primary Reading

- 本项目 [ADR-0087](../../architecture/decisions/0087-ui-home-station.md)：首页学习台——身份只问一次、闭环连成一条线；
- [`docs/product/ui-plan.md`](../../product/ui-plan.md)：界面按学习动线重做的方案与分期；
- 本项目 [ADR-0081](../../architecture/decisions/0081-review-link-and-params.md)：界面页面之间要带上下文；
- 本项目 [ADR-0076](../../architecture/decisions/0076-ui-in-ci.md)：界面进 CI，真浏览器点。

## 3. Cross References

| 来源 | 核心观点 | 与本轮的关系 |
| --- | --- | --- |
| [ADR-0015](../../architecture/decisions/0015-learning-domain-boundaries.md) | 同一个事实不放两处 | 首页不再新造一份「进度」——它用 `GET /dashboard` 已经给的那一份 |
| [ADR-0023](../../architecture/decisions/0023-diagnostic-assessment.md) | 「不知道」是一等状态 | 导轨的「评估」段看 `mastery` 是否为空，不拿 0 充数 |
| [ADR-0027](../../architecture/decisions/0027-application-services.md) | 诊断 → 进度 → 计划是一步 | 「诊断 done」既看计划里的 `diagnosis_id`，也看有没有知识点不是「未开始」 |
| [ADR-0085](../../architecture/decisions/0085-ui-context-and-assets.md) | 资源地址带内容指纹 | 新增的 `app.js` 导出与 `app.css` 规则自动被指纹覆盖 |

## 4. Compare and Challenge

**「一个端点一屏」与「六个页面各管一段」。** `GET /dashboard` 早就把 `next_step` / `points` / `weaknesses` / `plan` / `changes` / `due_reviews` 一屏拿齐了，可它只是第六个页面。**读模型齐了不等于产品到位**——学习者登记完目标，还得自己想到「去看板看看」。今天把看板的内容搬进首页，不是新增能力，是**改变「先看哪一屏」**（ui-plan §3 的结论）。

**「导轨状态」是事实还是读法？** 六段各自的状态（诊断做没做、计划排没排、练习留没留依据、评估有没有掌握度、计划改没改）**全部能从 `GET /dashboard` 的现有字段算出来**，所以它**不是新的事实，是新的读法**。这条界线很重要：**放后端就是给读模型再加一个派生字段**（ADR-0026 说派生值不落库，但那是落库；这里是接口契约），**放前端就是界面自己的解释**——后端字段变了，六段的判定要跟着改，这是今天的代价，写进 ADR-0087 的后果里。

**「身份只问一次」与「每页都能独立用」。** 删掉五页的身份表单（第二期）听起来像功能倒退——**单独打开一个 URL 时，页面不再问你是谁**。但身份本来就在 `localStorage` 里，**表单只是再问一遍**；而**页面之间传上下文不靠人抄**（ADR-0081）已经是既定规矩。今天先做第一期（首页不再问），第二期再收其余五页。

**「开始」链接带不带知识点？** 「下一步」是明确的某一个点（`next_step.point_id`），带上它更省事——但那样会话页就替学习者选了要学哪个点。**今天的取舍：不带**——会话页让学习者自己挑，**而且不自动开始会话**（会话有副作用：建记录、教练答一句，自动开始是替他做决定）。代价是**多一次点击**。

## 5. Engineering Practice

本轮五件事：

1. **`ui/assets/app.js` 加三个导出**：`sessionHref`（会话页链接，与 `progressHref` 同一路子）、`RAIL_SEGMENTS`（六段顺序）、`railStates`（六段状态）。**模块顶层不许碰 DOM**——`tests/test_ui.py` 用 node 直接 `import` 这个文件（只提供 `localStorage` / `fetch`）。
2. **`ui/index.html` 整页改成学习台**：身份卡（无凭证出表单，有凭证出「当前学习者 + 切换」）→ 学习台（目标选择、导轨、下一步、到期复习、刚发生了什么、知识点、薄弱点）→ 目标列表 → 建课折叠区 → 新建目标折叠区。**`#logout` 删除**——「切换」是唯一的出口。
3. **`ui/assets/app.css` 追加导轨样式**：用现成的 `--border` / `--muted` / `--accent` / `--accent-soft`，**无动效、无新配色**；指纹机制按 mtime 自动覆盖。
4. **`tests/test_ui_browser.py` 改三处、补四个用例**：`_make_course` 的折叠区选择器按标识点；两条登录用例改用「切换」；四个新用例覆盖验收第 1–4 条（一屏、身份只问一次、链接不自动开始会话、六个旧 URL 不重定向）。
5. **收口文档**：ADR-0087、本篇主题笔记、`docs/engineering/domain.md` §4.54、`docs/product/ui-plan.md` §8 与 `docs/product/demo-guide.md` 的说明、`docs/product/current-work.md` 的交接。

## 6. Reflection

1. **「读模型齐了」与「产品到位」是两件事。** 后端早就给齐了，缺的是「先看哪一屏」——**同一个能力，入口不同，学习者的路径就完全不同**。
2. **纯函数的测试比页面的测试便宜。** `railStates` 与 `sessionHref` 放在 `app.js` 里、模块顶层不碰 DOM，于是它们能被 node 直接 import 验；六段的判定逻辑因此不必靠浏览器点出来。
3. **删掉一个按钮比加一个按钮难。** `#logout` 删了以后，「登出」的语义要有人接——「切换」接上了（清三样、回登记）。**留着一个没人用的出口，比没有更糟**：它让人以为「登出」是另一件事。
4. **界面上的状态词要跟领域层一一对应。** 导轨六段用的是闭环的名字，不是学习状态的名字（`STATE_LABELS` 那一套）——**两套词表混在一起，读者会以为「学习」是某个知识点状态**。

## 7. Output

- Code / PR: `src/agent_learning_coach/ui/index.html`（整页重写）、`ui/assets/app.js`（三个导出）、`ui/assets/app.css`（导轨样式）、`tests/test_ui_browser.py`（改三处、补四例）
- Tests: `tests/test_ui_browser.py` 新增四条用例；`AGLC_REQUIRE_BROWSER=1` 下真浏览器跑
- ADR: [0087](../../architecture/decisions/0087-ui-home-station.md)
- Article Notes: [`docs/product/ui-plan.md`](../../product/ui-plan.md)、[`docs/engineering/domain.md`](../../engineering/domain.md) §4.54
- Unresolved Questions:
  - 第二期：五页的身份表单改成只读上下文条、去掉重复的「接下来」区块（验收标准待定）
  - 第三期：诊断与计划并进旅程
  - 导轨六段的状态是界面的读法——后端字段变了要跟着改
