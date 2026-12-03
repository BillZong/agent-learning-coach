# Topic: Documentation & Demo

> Day 66 | Phase 5 · Productization | 主教材:-(本阶段无主教材章节) | 外部参考:-(交付日无新增外部阅读) | 本项目 ADR-0069(**交付收口** ✓✓)

## 一、这一天的性质

**前 65 天把东西造出来了** ✓✓--**今天要做的是让它「能被交出去」** ✓✓。

**一个具体的检验** ✓✓--**「代码在仓库里」不等于「交付了」** ✗✗--**别人 clone 下来
跑不起来** ✗✗，**那就没有交付** ✗✗ ✓✓。

## 二、Docker 与 Compose--两个坑都是实测撞出来的

**`Dockerfile`** ✓✓--**Python 3.13 + uv 0.13.0** ✓✓--**版本钉死** ✓✓ ✓✓。
**`docker-compose.yml`** ✓✓--**`api`（内存仓储）+ `db`（PostgreSQL 18 + pgvector）**
✓✓ ✓✓。

**坑一** ✗✗--**PostgreSQL 18 的卷要挂在 `/var/lib/postgresql`** ✗✗--**挂在
`/var/lib/postgresql/data` 会被镜像拒绝启动** ✗✗（**18 版改了数据目录的组织方式**
✓✓--**为了让 `pg_upgrade --link` 能用** ✓✓）✓✓。

**坑二** ✗✗--**库名要跟测试的硬编码一致** ✗✗--**`tests/test_pgvector_store.py` 写
的是 `dbname=rag`** ✗✗--**compose 用 `aglc` 就连不上** ✗✗ ✓✓ ✓✓。

**坑三** ✗✗--**对外端口用 5433** ✗✗--**5432 常被本机的 PostgreSQL 占了** ✗✗ ✓✓。

**启动验证** ✓✓--**API 起来、界面 200、看板有响应、16 张表建出来、pgvector 装上、
21 个迁移与 pgvector 测试全过** ✓✓ ✓✓。

## 三、威胁模型不新建,只更新

**Day 7 就有一份** ✓✓（**T1–T15** ✓✓）--**今天复核并更新** ✓✓：**补了 T16（API
没有认证）、T17（轨迹带完整对话）** ✓✓、**把 T10 从「未缓解」改成「部分缓解」**
✓✓（**人工确认机制已经有了** ✓✓）✓✓。

**两份威胁模型比一份更让人困惑** ✗✗ ✓✓。

## 四、文档的分工

| 文档 | 讲什么 |
| ---- | ------ |
| **README** ✓✓ | **这是什么、怎么跑、门禁、文档在哪、已知边界** ✓✓ |
| **架构** ✓✓ | **分层、组件、12 周前后的对比** ✓✓ |
| **API 文档** ✓✓ | **端点、约定、错误形状、SSE** ✓✓ |
| **Demo 指南** ✓✓ | **三条路线 + 十分钟脚本** ✓✓ |
| **威胁模型** ✓✓ | **T1–T17 逐条** ✓✓ |
| **四篇评审报告** ✓✓ | **Agent 评估 / 学习评估 / 可靠性 / 安全** ✓✓ |

**已知边界写在 README 的最后** ✓✓--**没有多用户、没有真实学习效果证据、没有 SQL
适配器、没有分布式可靠性** ✗✗--**都在台账上** ✓✓ ✓✓。

## 五、知识输出

**四篇文章** ✓✓--**Agent Runtime Engineering** ✓✓、**Reliable Agent System** ✓✓、
**Memory and RAG Engineering** ✓✓、**Agent Evaluation and Observability** ✓✓
--**12 周的笔记蒸馏成四篇能对外讲的东西** ✓✓ ✓✓。

## 六、踩到的坑

- **PostgreSQL 18 的卷路径变了** ✗✗ ✓✓
- **compose 的库名要跟测试的硬编码一致** ✗✗ ✓✓
- **本机 5432 被占了** ✗✗ ✓✓
- **重复写了一份威胁模型** ✗✗--**写完才发现 Day 7 已经有一份** ✗✗ ✓✓

## 七、未决问题

- **Docker 验证只做了 macOS** ✗✗--**Linux 上没验** ✗✗--**CI 里也没有 Docker**
  ✗✗ ✓✓
- **多用户** ✗✗--**API 没有认证** ✗✗（**S-1** ✓✓）✓✓
- **真实学习者** ✗✗--**学习效果没有证据** ✗✗ ✓✓
- **分布式可靠性** ✗✗--**租约、断点续跑、告警阈值** ✗✗ ✓✓

## 八、产出

- `Dockerfile` + `docker-compose.yml` + `migrations/0000_extensions.sql` ✓✓
- **`README.md` 重写** ✓✓
- **`docs/engineering/api.md`** ✓✓
- **`docs/product/demo-guide.md`** ✓✓
- **`docs/architecture/architecture.md` 更新** ✓✓
- **`docs/engineering/threat-model.md` 更新** ✓✓（**T16、T17** ✓✓）
- ADR-0069 ✓✓

## 关联

- ADR Notes: [0069](../../architecture/decisions/0069-delivery-docs-and-demo.md)
- Article Notes: [demo-guide.md](../../product/demo-guide.md)、[api.md](../../engineering/api.md)
- Unresolved Questions:
 - Docker 的 Linux 验证(v)
 - 多用户与认证(台账 P5-5 / S-1 v)
 - 真实学习者(v)
 - 分布式可靠性(v)
