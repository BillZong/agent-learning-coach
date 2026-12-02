# Topic: Async Task API

> Day 58 | Phase 5 · Productization | 主教材:-(本阶段无主教材章节) | 外部参考:**Server-Sent Events 规范**(WHATWG HTML §9.2,事件流格式与 `Last-Event-ID` 重连 ✓✓);**FastAPI 的 `fastapi.sse`**(`EventSourceResponse` 与 `ServerSentEvent` ✓✓,保活 ping 与 `X-Accel-Buffering` ✓✓);**JSON:API 的异步任务约定**(提交返回资源与状态查询 ✓✓);**长任务与 human-in-the-loop 的常见形状**(确认对象、幂等确认、拒绝路径 ✓✓) | 本项目 ADR-0001(**领域优先 / 技术解耦** ✓✓)、ADR-0009(**HITL:区分「没答」与「说不」** ✓✓、**缺失批准按拒绝** ✓✓)、ADR-0026(**只存历史不存派生值** ✓✓)、ADR-0057(**人工确认边界** ✓✓)、ADR-0060(**API 层薄翻译层** ✓✓)

## 一、任务是什么

**「要跑很久、并且要把进展告诉外界的工作」** ✓✓。

**它不是计划里的一个步骤** ✗✗--`core.agent.planning` 里的 `PlanTask` 是**模型自
己拆出来的待办** ✓✓,**活在一次 run 里面** ✓✓;**任务是跨请求的** ✓✓--**提交
之后客户端可以断开,几天之后再回来问结果** ✓✓ ✓✓。

**两套「task」各管各的** ✗✗--**混起来读代码的人会以为它们是一回事** ✗✗ ✓✓。

## 二、事件是唯一权威

**任务记录里只有事件历史,没有「当前状态」字段** ✓✓--**状态是把事件折叠出来的**
✓✓(ADR-0026 ✓✓)。

**存了状态就要同步两处** ✗✗--**两处迟早会漂** ✗✗ ✓✓。

**读的时候重跑不变量** ✓✓--**事件链非法就在解码时被拒** ✓✓--**坏数据出不来领
域层** ✓✓ ✓✓。

**七个状态** ✓✓:

| 状态 | 回答的问题 |
| ---- | ---------- |
| `queued` | 收到了吗 |
| `running` | 在跑吗 |
| `waiting_confirmation` | 在等人吗 |
| `succeeded` | 成了吗 |
| `failed` | 坏了吗 |
| `cancelled` | 被叫停了吗 |
| `rejected` | 人说了不吗 |

**「等人确认」与「人说不」是两个** ✓✓--**这是 ADR-0009 的老规矩** ✓✓
(**区分「人没答」与「人说不」** ✓✓)。**合成一个布尔值就把这两件事混了** ✗✗ ✓✓。

**事件种类与状态不是一一对应** ✓✓--`confirmed` 之后是「在跑」✓✓(**人点头了,
但活还没干完** ✓✓);`progress` 不改状态 ✓✓ ✓✓。

## 三、迁移表

**显式写出来** ✓✓--**非法迁移在发生前被拒** ✗✗,**不能等到跑起来才崩** ✗✗ ✓✓。

**`waiting_confirmation → waiting_confirmation` 也是一条边** ✓✓--**提案变了要
重新问** ✓✓ ✓✓。

## 四、事件序号是 SSE 的游标

**序号从 1 开始、连续** ✓✓。

**客户端断开重连时带着 `Last-Event-ID` 回来** ✓✓--**服务端就知道该从哪一条接着
发** ✓✓;**没有序号就只能说「从头再发一遍」** ✗✗ ✓✓。

**实测确认** ✓✓--FastAPI 的 SSE 帧格式是 `event:` / `data:` / `id:` 三行加一个
空行 ✓✓,**`id` 就是我们给的序号** ✓✓ ✓✓。

## 五、两段式处理器

```
prepare  --算清楚要做什么-->  要等人确认?  --> 等
                                              |
                                          人点头
                                              v
complete --把事做完--> succeeded
```

**为什么分两段** ✓✓--**等确认可能要等几天** ✓✓,**那时候进程早就换了** ✗✗。
**「待确认的内容」在任务记录里** ✓✓,**新的进程接手时读得到** ✓✓ ✓✓。

**做成「一个协程挂在原地等」的后果** ✗✗--**进程一重启,等待就丢了** ✗✗,
**而且连接要挂几天** ✗✗ ✓✓。

## 六、确认要有对象

**确认不是笼统地点一下「好」** ✗✗--**是「同意这一版提案」** ✓✓。

**所以待确认的内容带指纹** ✓✓--**提案变了,指纹就变** ✓✓。
**漂移了就重新问** ✓✓--**拿旧的确认去批准新的提案是不行的** ✗✗ ✓✓。

**这补上了 Day 56 的一个缺口** ✓✓--`adapt(confirmed=True)` 原来**不校验确认的
内容与当初展示的是不是同一版** ✗✗ ✓✓。

**为此给 `AdaptationService` 拆出 `preview()`** ✓✓--**算清楚要改成什么样,但不
写** ✓✓--**预览没有副作用** ✓✓ ✓✓。

## 七、SSE 自己收尾

**流挂到「没有外部输入就不会再变」为止** ✓✓--**终态** ✓✓,**或者「等人确认」
** ✓✓。

**不一直挂着** ✗✗--**一个可能几小时后才来的人,不该让服务器替它守着一根连接**
✗✗ ✓✓。**等确认的那一段由客户端自己发起** ✓✓ ✓✓。

## 八、轮询而不是订阅

**存储层没有「订阅」这个口子** ✗✗--**加一个就等于把推送机制塞进存储** ✗✗
(**存储只负责存取** ✓✓)。**事件都在同一份记录里** ✓✓,**读一次切一刀就够**
✓✓ ✓✓。

## 九、P4-3 落地

**Phase 4 验收里欠着的一条** ✓✓:

> 「学习者能够理解并控制计划调整」--机制全有,**但学习者看不到、也没法说不**--**没
> 有入口** ✓✓。

**入口就是 Task API 的一个端点** ✓✓:

```
POST /api/v1/tasks/{task_id}/confirmation  {"decision": "approve" | "reject", "reason": "..."}
```

**「点头」与「说不」是两个值,不是布尔** ✓✓--**布尔分不出「还没答」与「明确拒
绝」** ✗✗ ✓✓。**拒绝必须给理由** ✓✓--**理由要回填** ✓✓(ADR-0009 ✓✓)✓✓。

## 十、踩到的坑

- **`tuple(await f(x) for x in xs)` 不是合法写法** ✗✗--**异步生成器不能直接迭
  代** ✗✗--**要写成 `tuple([await f(x) for x in xs])`** ✓✓ ✓✓。
- **SSE 的路由函数体内的代码在开流之后才跑** ✗✗--**在里面抛错就变成「流到一
  半炸了」** ✗✗--**「任务不存在」这种检查要放在依赖里** ✓✓--**依赖在路由之前
  跑,错误处理器接得住** ✓✓ ✓✓。
- **`TestClient` 不用 `with` 的话,每次请求都起一个临时事件循环** ✗✗--**循环一
  关后台任务就死了** ✗✗--**要用 `with TestClient(app) as client:`** ✓✓ ✓✓。
- **负载信封的 `kind` 键会被顶掉** ✗✗--**任务也有一个 `kind` 字段** ✗✗--**要
  改名 `task_kind`** ✓✓(**仓库里 `document_kind` 已经这么干过了** ✓✓)✓✓。

## 十一、未决问题

- **没有 worker 捡起未完成的任务** ✗✗--**进程重启后 ``queued`` 与 ``running``
  的任务会卡住** ✗✗。
- **诊断与计划生成还没接成任务** ✗✗--**它们要调模型** ✗✗。
- **没有认证** ✗✗--**任务 id 谁都能猜到?** ✗✗(**id 是 sha256 推出来的,猜不
  到,但也没有「只能看自己的任务」这回事** ✗✗)✓✓。
- **确认的有效期** ✗✗--**几天前的待确认恢复时仍然有效** ✗✗(**ADR-0009 已经记
  过同一个边界** ✓✓)✓✓。
- **多租户隔离** ✗✗ ✓✓。

## 十二、产出

- `src/agent_learning_coach/core/tasks/types.py`--`TaskId`、`TaskState`、
  `TaskEventKind`、`TaskEvent`、`TaskConfirmation`、`TaskResult`、`Task` ✓✓
- `src/agent_learning_coach/core/tasks/transitions.py`--迁移表与纯函数 ✓✓
- `src/agent_learning_coach/core/storage/protocols.py`--`TaskRepository` 端口 ✓✓
- `src/agent_learning_coach/core/storage/memory.py`--`InMemoryTaskRepository` ✓✓
- `src/agent_learning_coach/core/storage/codecs.py`--`task_to_dict` /
  `task_from_dict` ✓✓
- `src/agent_learning_coach/core/application/tasks.py`--`TaskService`、
  `TaskHandler`、`TaskRunner`、`ConfirmationDrifted` ✓✓
- `src/agent_learning_coach/core/application/adaptation_task.py`--
  `AdaptationTaskHandler`、`proposal_fingerprint` ✓✓
- `src/agent_learning_coach/core/application/adaptation.py`--拆出 `preview()` ✓✓
- `src/agent_learning_coach/api/routers.py`--任务路由与 SSE ✓✓
- `tests/test_tasks.py`(36 个)、`tests/test_adaptation_task.py`(6 个)、
  `tests/test_async_api.py`(14 个)✓✓
- `examples/async_task.py`(七段演示)✓✓

## 关联

- ADR Notes: [0061](../../architecture/decisions/0061-async-task-api.md)
- Article Notes: [domain.md](../../engineering/domain.md) §4.34
- Unresolved Questions:
 - worker 捡起未完成的任务(生产化之前)v
 - 诊断与计划生成接成任务(Day 59+ v)
 - 认证与多租户(v)
 - 确认的有效期(v)
