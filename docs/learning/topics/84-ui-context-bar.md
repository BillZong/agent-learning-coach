# Topic: 五页的只读上下文条

> Day 84 ｜ Phase 5 · Productization & Delivery ｜ 主教材：—（本阶段无主教材章节） ｜ 外部参考：— ｜ 状态：已完成

## 1. Engineering Question

首页已经是学习台（ADR-0087），**其余五页还在各自问一遍身份**——怎么在不新增端点的前提下，让它们不再问第二遍，同时不把「我现在在看谁的东西」这件事藏起来？

## 2. Primary Reading

- 本项目 [ADR-0088](../../architecture/decisions/0088-ui-context-bar.md)：五页的只读上下文条——身份不再问第二遍；
- [`docs/product/ui-plan.md`](../../product/ui-plan.md)：界面按学习动线重做的方案与分期；
- 本项目 [ADR-0087](../../architecture/decisions/0087-ui-home-station.md)：首页学习台——身份只问一次；
- 本项目 [ADR-0085](../../architecture/decisions/0085-ui-context-and-assets.md)：页面之间要带上下文、资源要带指纹。

## 3. Cross References

| 来源 | 核心观点 | 与本轮的关系 |
| --- | --- | --- |
| [ADR-0015](../../architecture/decisions/0015-learning-domain-boundaries.md) | 同一个事实不放两处 | 上下文条显示的上下文与学习台显示的是同一份，不另造一份 |
| [ADR-0023](../../architecture/decisions/0023-diagnostic-assessment.md) | 「不知道」是一等状态 | 目标显示不出来时是「还没有」，不是空字符串 |
| [ADR-0070](../../architecture/decisions/0070-api-authentication.md) | 学习者作用域的端点要凭证 | 没凭证时五页不发请求——没凭证去请求只会拿到 401 |
| [ADR-0081](../../architecture/decisions/0081-review-link-and-params.md) | 页面之间传上下文不靠人抄 | 地址参数优先，其次 `aglc.goal`——人抄的那条路被删掉了 |

## 4. Compare and Challenge

**「自动填上」与「只读显示」。** 最省事的做法是把身份输入框留着、脚本替人填好。但那样界面**仍然在暗示「这里可以改」**——而改身份不是改框的事，是「切换」的事。**只读上下文条把「你现在看的是谁的」与「你要换人」分成两件事**：前者是显示，后者是动作。

**「每次都问一次目标」与「够了就不问」。** 上下文里有三个可能缺的：目标（从 `aglc.goal` 或地址来）、学习者、课程。**课程不在 `localStorage` 里**（ADR-0087 的背景第 5 条），所以只给目标标识时得问一次 `GET /goals/{goal_id}` 才能拿到课程。**那什么时候不问？** 学习者与课程都齐的时候——这时上下文条显示目标标识而不是目标陈述。**这是拿一句好话换一次请求**，值。

**「没有凭证时显示什么」。** 三种做法：照样渲染页面（然后满屏 401）、什么都不显示（学习者不知道发生了什么）、**只显示一行提示与一个去学习台的链接**。选了第三种——**没凭证时发请求是白费的**，而学习者要的是「下一步去哪」。**顺带一个决定**：**凭证失效（401）也回到同一行提示**——**坏凭证也得留得下出口**，否则学习者被卡在一个只会说 401 的页面上。

**「静态的「接下来」与数据段的「接下来」不是一回事」。** 诊断 / 计划 / 会话三页底部的「接下来」是**样板话**——「诊断做完就去计划页」，这句话放在哪一頁都一样。进度页与看板的 `#next-step` 是**现算的事实**——「还差 N 个：k1、k2」与「第一个还没学会的单元」。**今天删掉前者、留下后者**；判据不是长像，是**它是不是这一页算出来的东西**。

**导轨只留首页。** 五页各放一份导轨，等于又造了一套导航（ADR-0087 刚删掉一个）。**上下文条上的「回学习台」就是回那条线的入口**——一条链接，比六段复刻便宜。

## 5. Engineering Practice

本轮六件事：

1. **`ui/assets/app.js` 加五个导出**：`hasCredential` / `resolveContext` / `renderContext` / `renderNoCredential` / `switchLearner`。**模块顶层不许碰 DOM**——`tests/test_ui.py` 用 node 直接 `import` 这个文件（只提供 `localStorage` / `fetch`）。
2. **五页同构的上下文条与启动骨架**：一段逐字相同的标记 + 一个 `start()`（没凭证 → 只留提示；上下文不全 → 正文藏起来；齐了 → 自动加载）。**「刷新」只挂一次**，「切换」用 `onclick` 接（重画不会把监听挂成两份）。
3. **五页各按自己的必需上下文裁剪**：诊断 / 计划要目标，进度 / 会话 / 看板要学习者与课程。会话页的「知识点」**仍然是输入框**——学哪个点是学习者选的。
4. **`ui/assets/app.css` 补一条 `[hidden] { display: none !important; }`**——**`.actions` 是 `display: flex`，它盖掉了 `hidden` 属性**。**这是今天踩到的唯一一处「样式与语义打架」**：页面逻辑对、界面不对。
5. **`tests/test_ui_browser.py` 改八处、补七个用例**：进页助手 `_open_with_context`（先回学习台，它会记住目标）；七个新用例逐条覆盖验收第 1–6 条，外加「刷新会重新加载」。
6. **收口文档**：ADR-0088、本篇主题笔记、`docs/engineering/domain.md` §4.55、`docs/product/ui-plan.md` §8 与 `docs/product/demo-guide.md`、`docs/product/current-work.md` 的交接。

## 6. Reflection

1. **「藏起来」这件事有两层：DOM 与样式。** `hidden` 属性是 DOM 层的语义，但**类选择器里的 `display` 会盖掉它**——`.actions{display:flex}` 一句就让五页的上下文条在没凭证时仍然露着。**语义写在 HTML、样式写在 CSS，两边要一起看**；今天的失败是「页面逻辑对、界面不对」的那一类。
2. **「不发请求」是一条可以测的要求。** 「没凭证时只显示提示」听起来是描述，**它其实蕴含「一个请求都不发」**——测试里 `screen.failures == []` 才是它的证据。
3. **「切换」有两种落点，同一个语义。** 首页是就地重绘（登记表单立刻出现），五页是跳回首页。**同一个动作有两个实现不是 bug，是两个位置各自的合理落点**——但**语义必须一样**：都是「清掉这台机器上记着的三样」。
4. **删掉一块样板话，比加一块样板话难。** 删了之后要回答「学习者接下来去哪」——答案是**上下文条上的「回学习台」**。**留着一个没人维护的静态块，它会一直假装自己是导航**。

## 7. Output

- Code / PR: `src/agent_learning_coach/ui/{diagnosis,plan,progress,session,dashboard}.html`（上下文条与启动骨架）、`ui/assets/app.js`（五个导出）、`ui/assets/app.css`（`[hidden]` 规则）、`tests/test_ui_browser.py`（改八处、补七例）
- Tests: `tests/test_ui_browser.py` 新增七条用例；`AGLC_REQUIRE_BROWSER=1` 下真浏览器跑，24 条全绿无 skip
- ADR: [0088](../../architecture/decisions/0088-ui-context-bar.md)
- Article Notes: [`docs/product/ui-plan.md`](../../product/ui-plan.md)、[`docs/engineering/domain.md`](../../engineering/domain.md) §4.55
- Unresolved Questions:
  - 第三期：诊断与计划并进旅程（验收标准要在开工前先定）
  - 五页不再支持「看别人的进度」——跨学习者得改地址参数
  - 上下文齐时不问目标，于是上下文条只显示目标标识而不是陈述
