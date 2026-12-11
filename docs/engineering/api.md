# API 文档

> 日期：2026-12-03 ｜ Phase 5 · Productization ｜ 对应 ADR-0060（薄翻译层 ✓✓）

**这份文档讲三件事** ✓✓：**有哪些端点** ✓✓、**请求长什么样** ✓✓、
**错误长什么样** ✓✓。

**机器可读的版本在 `/openapi.json`** ✓✓--**那是唯一准确的契约** ✓✓
（**FastAPI 从类型注解生成** ✓✓）✓✓。**这份文档讲的是「为什么这样设计」** ✓✓ ✓✓。

---

## 1. 约定

| 项 | 约定 |
| -- | ---- |
| **前缀** ✓✓ | **`/api/v1`** ✓✓--**带版本号** ✓✓--**接口一发布就改不动** ✗✗ ✓✓ |
| **界面** ✓✓ | **`/ui`** ✓✓--**与接口分开** ✓✓--**同源** ✓✓--**所以不需要 CORS** ✓✓ ✓✓ |
| **编码** ✓✓ | **JSON** ✓✓（**请求与响应都是** ✓✓）✓✓ |
| **校验** ✓✓ | **Pydantic** ✓✓--**校验在 API 层** ✓✓，**业务规则在领域层** ✓✓ ✓✓ |
| **错误** ✓✓ | **统一响应体** ✓✓--**五种错误一个形状** ✓✓ ✓✓ |

**认证** ✓✓--**每学习者一把密钥** ✓✓（**ADR-0070** ✓✓）--**学习者作用域与目标
作用域的请求都要带 ``Authorization: Bearer <key>``** ✓✓ ✓✓。

---

## 2. 资源

| 资源 | 路径 | 端点 |
| ---- | ---- | ---- |
| **学习者** ✓✓ | `/learners` ✓✓ | `POST` 登记 ✓✓、`GET /{id}` 读 ✓✓、`GET /{id}/goals` 列目标 ✓✓ |
| **课程** ✓✓ | `/courses` ✓✓ | `POST` 登记 ✓✓、`GET /{id}` 读 ✓✓ |
| **目标** ✓✓ | `/goals` ✓✓ | `POST` 登记 ✓✓、`GET /{id}` 读 ✓✓、`POST /{id}/requirements` 绑要求 ✓✓、`POST /{id}/transitions` 迁移 ✓✓ |
| **诊断** ✓✓ | `/goals/{id}/diagnoses` ✓✓、`/diagnoses/{id}` ✓✓ | `POST` 记诊断 ✓✓、`GET` 读 ✓✓、`GET /goals/{id}/diagnoses` 列 ✓✓ |
| **计划** ✓✓ | `/goals/{id}/plan` ✓✓ | `POST` 生成或修订 ✓✓、`GET` 读当前版本 ✓✓、`GET /goals/{id}/plan/versions` 读历史 ✓✓ |
| **进度** ✓✓ | `/progress` ✓✓ | `GET ?learner_id=&course_id=` ✓✓--**身份是一对** ✓✓ ✓✓ |
| **练习** ✓✓ | `/exercises` ✓✓ | `POST` 登记 ✓✓、`GET ?point_id=` 列 ✓✓ |
| **诊断题** ✓✓ | `/goals/{id}/exercises` ✓✓ | `POST` 登记 ✓✓、`GET` 列 ✓✓--**与练习是两回事** ✓✓ ✓✓ |
| **作答** ✓✓ | `/submissions` ✓✓ | `POST` 提交 ✓✓--**当场返回反馈** ✓✓ ✓✓ |
| **评分标准** ✓✓ | `/rubrics` ✓✓ | `GET ?exercise_id=` ✓✓--**学习者要看得见标准** ✓✓ ✓✓ |
| **会话** ✓✓ | `/sessions` ✓✓ | `POST` 开 ✓✓、`GET /{id}` 读 ✓✓、`GET ?learner_id=&course_id=` 列 ✓✓、`POST /{id}/messages` 问一句 ✓✓ |
| **看板** ✓✓ | `/dashboard` ✓✓ | `GET ?learner_id=&course_id=&goal_id=&now=` ✓✓--**一屏拿齐** ✓✓ ✓✓ |
| **复习** ✓✓ | `/reviews` ✓✓ | `POST` 记复习 ✓✓、`GET /due` 该复习哪些点 ✓✓--**`now` 必填** ✓✓ ✓✓ |
| **异步任务** ✓✓ | `/tasks` ✓✓ | `POST` 提交 ✓✓、`GET /{id}` 查 ✓✓、`POST /{id}/cancel` 取消 ✓✓、`POST /{id}/confirmation` 回答确认 ✓✓、`POST /{id}/events/ticket` 换一张事件流票 ✓✓、`GET /{id}/events?ticket=` 事件（SSE ✓✓）✓✓ |

**幂等** ✓✓--**`POST /tasks` 接受 `Idempotency-Key` 请求头** ✓✓--**同一个键重发不会
产生第二个任务** ✓✓ ✓✓（ADR-0067 ✓✓）✓✓。

---

## 2.5 认证

**登记学习者时返回一把密钥** ✓✓--**明文只出现这一次** ✗✗ ✓✓：

```bash
curl -X POST http://127.0.0.1:8000/api/v1/learners \
  -H 'Content-Type: application/json' -d '{"name": "小林"}'
# → {"id": "learner-…", "name": "小林", "api_key": "aglc.learner-….…"}
```

**之后每个学习者作用域的请求都要带上它** ✓✓：

```bash
curl http://127.0.0.1:8000/api/v1/progress?learner_id=learner-…&course_id=course-… \
  -H 'Authorization: Bearer aglc.learner-….…'
```

**规则** ✓✓：

| 情形 | 结果 |
| ---- | ---- |
| **没有凭证** ✗✗ | **401** ✗✗ |
| **凭证不对** ✗✗ | **401** ✗✗ |
| **凭证是别人的** ✗✗ | **401** ✗✗--**不给 403** ✗✗（**枚举口** ✗✗）✓✓ |
| **读一个不存在的学习者** ✗✗ | **401** ✗✗--**不是 404** ✗✗ ✓✓ |
| **目标作用域的端点**（**路径里只有 ``goal_id``** ✓✓） | **401** ✗✗--**先认证，再看目标存不存在** ✗✗ ✓✓ |

**目标作用域的端点怎么认出主人** ✓✓--**从目标与会话解析出学习者** ✓✓：

```bash
curl http://127.0.0.1:8000/api/v1/goals/goal-…/plan   -H 'Authorization: Bearer aglc.learner-….…'
```

**规则** ✓✓：**凭证对应的人不是这个目标的主人，就 401** ✗✗--**不给 403** ✗✗
（**枚举口** ✗✗）✓✓ ✓✓。

**密钥丢了就重新签发** ✗✗--**明文不可找回** ✗✗ ✓✓。

**明文只在登记那一刻出现** ✓✓--**调用方得自己留着** ✓✓--**界面存在
`localStorage` 里** ✓✓--**之后每个请求都带上** ✓✓（ADR-0075 ✓✓）✓✓。

**没有重签发的端点** ✗✗--**「拿学习者标识换钥匙」等于任何人都能顶替那个
学习者** ✗✗--**标识不是凭证** ✗✗ ✓✓。

## 2.6 `now` 与「不知道」

**到期复习是按时刻算的** ✓✓--**没有时刻就没有「到期」这回事** ✗✗ ✓✓：

| 端点 | 不给 `now` | 结果 |
| ---- | ---- | ---- |
| `GET /reviews/due` ✓✓ | **422** ✗✗ | **整个请求就是那个问题** ✓✓--**答不了就拒绝** ✓✓ |
| `GET /dashboard` ✓✓ | **那一段是「不知道」** ✓✓ | **看板是多段的一屏** ✓✓--**一段答不了就降级那一段** ✓✓ |

**看板怎么分「不知道」与「没有」** ✓✓--**看 `reviews_at`** ✓✓--**为空 = 没问过**
✓✓，**有值而 `due_reviews` 为空 = 真的没有到期** ✓✓ ✓✓。

**时间戳由客户端给** ✓✓--**诊断、计划、会话、复习记录都是这样** ✓✓--**到期
也就按同一个钟算** ✓✓ ✓✓。

---

## 3. 一个例子

**记一次作答并当场拿反馈** ✓✓：

```bash
curl -X POST http://127.0.0.1:8000/api/v1/submissions \\
  -H 'Content-Type: application/json' \\
  -d '{
        "learner_id": "learner-1",
        "exercise_id": "ex-1",
        "kind": "choices",
        "choices": ["b"],
        "at": 1700000000.0
      }'
```

```json
{
  "verdict": "correct",
  "score": 1.0,
  "attempt": 1,
  "feedback": "选对了。"
}
```

**响应里没有正确选项** ✓✓--**答案不外泄** ✓✓（ADR-0063 ✓✓）✓✓。

---

## 4. 错误

**五种错误一个形状** ✓✓：

```json
{
  "error": {
    "code": "not_found",
    "message": "目标 goal-nobody 不存在",
    "detail": "..."
  }
}
```

| code | HTTP | 什么时候 |
| ---- | ---- | -------- |
| `domain_error` ✓✓ | 422 ✓✓ | **领域层拒绝** ✓✓--**规则不满足** ✓✓ |
| `not_found` ✓✓ | 404 ✓✓ | **引用的记录不存在** ✓✓ |
| `conflict` ✓✓ | 409 ✓✓ | **版本冲突** ✓✓--**乐观锁** ✓✓ |
| `workflow_error` ✓✓ | 409 ✓✓ | **用例执行失败** ✓✓ |
| `internal_error` ✓✓ | 500 ✓✓ | **没预料到的** ✓✓ |

**「原始错误是事实依据」** ✓✓（ADR-0022 ✓✓）--**`message` 是给人看的摘要** ✓✓，
**`detail` 是给排查看的原文** ✓✓ ✓✓。

---

## 5. 流式

**任务的进度走 SSE** ✓✓——**但事件流凭票开，不凭 `Authorization` 头** ✓✓（ADR-0095 ✓✓）。

**为什么要票** ✓✓：**浏览器原生的 `EventSource` 发不了自定义请求头** ✗✗——**而密钥
不能进查询串** ✗✗（ADR-0070 ✓✓）✓✓。

```bash
# 1. 用凭证换一张票（60 秒、无状态签名）。
curl -X POST -H "Authorization: Bearer $KEY" \
  http://127.0.0.1:8000/api/v1/tasks/task-1/events/ticket

# 2. 拿票开流。
curl -N "http://127.0.0.1:8000/api/v1/tasks/task-1/events?ticket=$TICKET"
```

**票不是密钥** ✓✓：**60 秒过期** ✓✓、**只换这一条任务的事件流** ✓✓、**票里没有密钥**
✓✓——**漏进日志也换不出别的东西** ✓✓ ✓✓。

**票是无状态签名票** ✓✓（ADR-0096 ✓✓）--**哪个 worker 都能验** ✓✓，**所以多 worker
不用共享存储** ✓✓--**代价是同一张票在过期前能再用** ✗✗（**明说的取舍** ✓✓）✓✓。

**多 worker 要给同一把密钥** ✓✓--**环境变量 `AGLC_TICKET_SECRET`** ✓✓；**不给就是
每个进程自己一把** ✗✗--**单进程够用** ✓✓--**`/health` 会说清是「共享」还是
「per-process」** ✓✓ ✓✓。

**流挂到「没有外部输入就不会再变」为止** ✓✓--**终态** ✓✓、**`waiting_confirmation`**
✓✓--**它会挂几个小时等人点头** ✗✗，**所以不该一直挂着** ✗✗ ✓✓。

**轮换密钥** ✓✓（ADR-0097 ✓✓）：

| 变量 | 作用 |
| ---- | ---- |
| `AGLC_TICKET_SECRET` | **当前密钥**--**签票用它** ✓✓ |
| `AGLC_TICKET_SECRET_PREVIOUS` | **正在退役的旧密钥**--**只验不签** ✓✓ |
| `AGLC_TICKET_SECRET_PREVIOUS_EXPIRES_AT` | **旧密钥的死期（epoch 秒）**--**绝对时刻** ✓✓ |

**三步** ✓✓：①**新钥进 `AGLC_TICKET_SECRET`、旧钥进 `..._PREVIOUS`、死期写进
`..._EXPIRES_AT`** ✓✓（**死期算出来填进去**：`date -d '+5 min' +%s` ✓✓）；②**滚动重启
所有 worker** ✓✓；③**到期之后旧密钥自动作废** ✓✓--**不用再重启、不用再删** ✓✓--**环境
变量里那份旧钥留着也无害** ✓✓（**它已经死了** ✓✓），**顺手清掉是清理** ✓✓ ✓✓。

**死期是绝对时刻** ✓✓（ADR-0098 ✓✓）--**重启也复活不了旧密钥** ✓✓✓✓--**忘了删不会
变成后门** ✓✓。**给了旧密钥却没给死期 → 开工报错** ✓✓（**否则它永远有效** ✗✗）✓✓。

`/health` 的 `ticket_rotation` ✓✓：`none` ✓✓、`previous-active`（还没到死期）✓✓、
`previous-expired`（**已经死了**）✓✓ ✓✓。

**断线重连** ✓✓--**带 `Last-Event-ID` 接上** ✓✓；**票已经用掉了，要再换一张** ✓✓ ✓✓。

**确认入口** ✓✓--**`POST /tasks/{id}/confirmation`** ✓✓--**这是学习者控制计划的
唯一入口** ✓✓（ADR-0059 ✓✓）✓✓。

---

## 相关文档

- **架构**：[`../architecture/architecture.md`](../architecture/architecture.md) §3.1 ✓✓
- **ADR-0060**：[`../architecture/decisions/0060-api-design.md`](../architecture/decisions/0060-api-design.md) ✓✓
- **ADR-0061**：[`../architecture/decisions/0061-async-task-api.md`](../architecture/decisions/0061-async-task-api.md) ✓✓
- **威胁模型**：[`../engineering/threat-model.md`](./threat-model.md) ✓✓
- **Demo 指南**：[`../product/demo-guide.md`](../product/demo-guide.md) ✓✓
