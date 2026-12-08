# Topic: 文档的入口层与分层主线

> Day 82 ｜ Phase 5 · Productization & Delivery ｜ 主教材：—（本阶段无主教材章节） ｜ 外部参考：— ｜ 状态：已完成

## 1. Engineering Question

文档自己也会烂——怎么让「先读哪一篇」「某个说法还成立吗」变成可核对的东西？

## 2. Primary Reading

- 本项目 [ADR-0080](../../architecture/decisions/0080-docs-links-and-claims.md)：文档的链接与说法——不给会过期的承诺；
- 本项目 [ADR-0078](../../architecture/decisions/0078-technical-summary.md)：技术总结——它不重复报告；
- [`tests/test_docs_links.py`](../../../tests/test_docs_links.py)：文档链接的检查，只查文件存在。

## 3. Cross References

| 来源 | 核心观点 | 与本轮的关系 |
| --- | --- | --- |
| [ADR-0001](../../architecture/decisions/0001-init-architecture.md) | 领域优先、技术解耦 | 架构文档以四层为主线写，正是这两条原则的落点 |
| [ADR-0015](../../architecture/decisions/0015-learning-domain-boundaries.md) | 同一个事实不放两处 | 数字的值只写在技术总结，现查命令只写在文档入口 |

## 4. Compare and Challenge

**「日期 = 快照合法」与「数字必须能现查」。** ADR-0080 §2 说：带日期的数字是快照，过期不算说谎；没日期的数字是承诺，过期就是说谎。这句话是对的，但只覆盖了一半——**日期只说明「什么时候算的」，不说明「现在还对不对」**。Day 74 的技术总结带着日期，数字照样错了八天，因为读者没法核。今天把每一类数字配一条现查命令，命令放在唯一一处，「快照」就从「相信我」变成「自己看」。

**「索引靠人维护」与「测试只查链接存在、不查索引自洽」。** `tests/test_docs_links.py` 查的是「链接指向的文件在不在」，不查「索引有没有多一行、少一行、指错了文件」。今天发现的正是这三样：ADR 索引里 `0084` 重复一行、主题笔记索引里 Day 80 重复一行、Day 51 / 53 指向两份「状态：未开始」的模板而真笔记没进索引。**重复行不会断链，测试抓不到。**

**「写文档」与「删假话」。** 这一轮最有价值的动作不是新增，是删：架构文档里「尚未建模」「SQL 适配器待交付」，领域文档里九条已被兑现的「未覆盖」。**留着比不写更坏**——它让读的人以为还没做。

## 5. Engineering Practice

本轮五件事，全部只动文档：

1. **入口层**：新增 `docs/README.md`（路由表 + 目录地图 + 数字现查命令 + 已知坏味道），根 README 的文档表指向它；
2. **四层主线**：`architecture.md` 整篇重写，每层写「装什么、不装什么、依赖谁」，Agent 运行时与界面作为两个卫星；
3. **数字现查**：技术总结的数字当天重算，每类数字配一条命令（命令集中在 `docs/README.md` §4）；
4. **界面方案**：新增 `docs/product/ui-plan.md`，状态提案，代码另开一轮；
5. **索引自洽**：删两处重复行、删两份 stub 模板、索引改指真笔记。

## 6. Reflection

1. **会过期的东西要么带现查命令，要么别写。** 只有日期不够——日期解释「什么时候算的」，不解释「现在还对不对」。
2. **索引不自洽比没有索引更坏。** 没有索引，读者知道自己在摸黑；不自洽的索引会让读者以为某个决定没有记录、或者某个文件不存在。
3. **文档比代码更容易烂，因为代码有测试守着，文档没有。** Day 76 给文档加了链接检查，今天补的是「说法」这一半——链接断了测试能抓，说法过期测试抓不到，只能靠当天核对。

## 7. Output

- Code / PR: 纯文档轮，不改 `src/`、`tests/`、`examples/`、`migrations/`、`pyproject.toml`
- Tests: 无新增（`tests/test_docs_links.py` 覆盖新文件的断链）
- ADR: [0086](../../architecture/decisions/0086-docs-index-and-layered-core.md)
- Article Notes: [`docs/README.md`](../../README.md)、[`docs/architecture/architecture.md`](../../architecture/architecture.md)、[`docs/product/ui-plan.md`](../../product/ui-plan.md)
- Unresolved Questions:
  - 界面动线的四个讨论点（`docs/product/ui-plan.md` §10）
  - Day 1 的主题笔记还是空模板
  - 文档锚点不查（误报会让人学会忽略红灯）
