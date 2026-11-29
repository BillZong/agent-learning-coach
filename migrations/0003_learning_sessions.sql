-- 0003_learning_sessions.sql —— 学习会话（Day 35）
--
-- 沿用 0001 / 0002 的三条原则：
--
-- 1. **身份与外键用列，内层形状用 JSONB。** 会话 id 由学习者、课程、焦点知识点
--    与开始时刻推导（可复现），学习者与课程归属是跨聚合引用，因此用列 + 外键；
--    **消息列表是内层列表**（随会话整体替换），因此用 JSONB。
-- 2. **只存事实，不存派生值。** 「这次会话用过哪些引用」是从消息里派生的——不存，
--    存了就成了第二份真相。
-- 3. **负载必须带 schema_version。**
--
-- **消息逐条存**（JSONB 数组），不是会话摘要：摘要会让「学习者怎么想错的」这条
-- 证据消失（DeepTutor 对现有系统的批评正是这一点）。
--
-- **正文可能很大**（整场对话的转录），因此用 JSONB 而不是 TEXT——它需要按会话
-- 整体读出，不需要参与字段级查询。

BEGIN;

CREATE TABLE learning_sessions (
    id              TEXT PRIMARY KEY,
    learner_id      TEXT NOT NULL REFERENCES learners (id) ON DELETE CASCADE,
    course_id       TEXT NOT NULL REFERENCES courses (id) ON DELETE CASCADE,
    focus_point_id  TEXT NOT NULL,
    mode            TEXT NOT NULL,
    messages        JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at      DOUBLE PRECISION NOT NULL DEFAULT 0,
    updated_at      DOUBLE PRECISION NOT NULL DEFAULT 0,
    payload         JSONB NOT NULL,
    revision        INTEGER NOT NULL DEFAULT 0,
    CONSTRAINT learning_sessions_mode CHECK (mode IN ('direct', 'socratic')),
    CONSTRAINT learning_sessions_messages_array CHECK (jsonb_typeof(messages) = 'array'),
    CONSTRAINT learning_sessions_payload_object CHECK (jsonb_typeof(payload) = 'object'),
    CONSTRAINT learning_sessions_payload_version
        CHECK (COALESCE(jsonb_typeof(payload -> 'schema_version'), 'missing') = 'number'),
    CONSTRAINT learning_sessions_payload_id CHECK (COALESCE(payload ->> 'session_id', '') = id),
    CONSTRAINT learning_sessions_payload_learner
        CHECK (COALESCE(payload ->> 'learner_id', '') = learner_id),
    CONSTRAINT learning_sessions_payload_course
        CHECK (COALESCE(payload ->> 'course_id', '') = course_id),
    CONSTRAINT learning_sessions_revision_non_negative CHECK (revision >= 0)
);

CREATE INDEX learning_sessions_learner_idx ON learning_sessions (learner_id, updated_at DESC);

COMMIT;
