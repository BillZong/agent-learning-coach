-- 0010_tasks.sql —— 异步任务（Day 58 的聚合，Day 68 才补上表）
--
-- **为什么补这张表** ✓✓：Day 58 交付了 ``TaskRepository`` 协议与进程内实现 ✓✓，
-- **但没有 DDL** ✗✗--**任务记录因此无处可存** ✗✗（进程一停就没了 ✗✗）✓✓。
-- **协议没有表，就不是「可选的实现」而是「缺一半」** ✗✗ ✓✓。
--
-- 沿用 0001 的三条原则 ✓✓：
--
-- 1. **身份与外键用列，内层形状用 JSONB** ✓✓。任务 id 是身份 ✓✓；**种类与对象是
--    跨聚合引用的事实**（谁处理它、它关于什么）✓✓--**用列** ✓✓--**好查** ✓✓；
--    **事件历史是内层形状**（随任务整体替换）✓✓--**用 JSONB** ✓✓ ✓✓。
-- 2. **只存历史，不存派生值** ✓✓--**状态由事件折叠出来** ✓✓（ADR-0026 ✓✓），
--    **库里没有 status 列** ✗✗ ✓✓。
-- 3. **负载必须带 schema_version** ✓✓--**不认识��版本明确拒绝** ✓✓（ADR-0026 §3 ✓✓）。
--
-- **为什么 ``kind`` 列叫 ``task_kind``** ✓✓：负载信封里的 ``kind`` 是**负载种类**
-- （"task" ✓✓），**任务自己的种类**在负载里叫 ``task_kind`` ✓✓--**两个"种类"不是
-- 一回事** ✗✗--**列名跟着负载里的名字走** ✓✓，免得读的人以为是同一个东西 ✗✗ ✓✓。
--
-- **事件不另存一列** ✓✓--**它就在负载里** ✓✓--**再存一份就是「同一个事实存两处」**
-- ✗✗（ADR-0015 ✓✓）✓✓。**别的表有冗余列** ✓✓--**那些是查询要用的** ✓✓；
-- **任务没有按事件查询的需求** ✓✓--**不冗余** ✓✓ ✓✓。

BEGIN;

CREATE TABLE tasks (
    id         TEXT PRIMARY KEY,
    task_kind  TEXT NOT NULL,
    subject    TEXT NOT NULL,
    payload    JSONB NOT NULL,
    revision   INTEGER NOT NULL DEFAULT 0,
    CONSTRAINT tasks_payload_object CHECK (jsonb_typeof(payload) = 'object'),
    CONSTRAINT tasks_payload_version
        CHECK (COALESCE(jsonb_typeof(payload -> 'schema_version'), 'missing') = 'number'),
    CONSTRAINT tasks_payload_id CHECK (COALESCE(payload ->> 'id', '') = id),
    CONSTRAINT tasks_payload_kind CHECK (COALESCE(payload ->> 'task_kind', '') = task_kind),
    CONSTRAINT tasks_payload_subject CHECK (COALESCE(payload ->> 'subject', '') = subject),
    CONSTRAINT tasks_revision_non_negative CHECK (revision >= 0)
);

-- 任务按「谁处理它」查 ✓✓--**处理者要挑自己该做的事** ✓✓ ✓✓。
CREATE INDEX tasks_task_kind_idx ON tasks (task_kind);

COMMIT;
