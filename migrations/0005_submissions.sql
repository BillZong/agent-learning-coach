-- 0005_submissions.sql —— 提交（Day 39）
--
-- 沿用 0001 / 0002 / 0003 / 0004 的三条原则：
--
-- 1. **身份与外键用列，内层形状用 JSONB。** 提交 id 由学习者、题目与尝试序号推导
--    （可复现）；学习者与题目归属是跨聚合引用，因此用列 + 外键；**答案与作答过程
--    是内层列表**（随提交整体替换），因此用 JSONB。
-- 2. **只存事实，不存派生值。** 「这个学习者做过哪些题」是从提交里派生的——不存，
--    存了就成了第二份真相。「当前答案是哪一次」也是派生的（取尝试序号最大的那次）。
-- 3. **负载必须带 schema_version。**
--
-- **每一次尝试都是一条独立记录**（ADR-0041）：学习者重做的过程本身就是证据。
-- 因此「学习者 + 题目 + 尝试序号」是唯一键——同一次尝试不会有两个记录。

BEGIN;

CREATE TABLE submissions (
    id              TEXT PRIMARY KEY,
    learner_id      TEXT NOT NULL REFERENCES learners (id) ON DELETE CASCADE,
    exercise_id     TEXT NOT NULL REFERENCES exercises (id) ON DELETE CASCADE,
    attempt         INTEGER NOT NULL,
    status          TEXT NOT NULL,
    answer          JSONB NOT NULL,
    process         JSONB NOT NULL DEFAULT '[]'::jsonb,
    error_message   TEXT NOT NULL DEFAULT '',
    submitted_at    DOUBLE PRECISION NOT NULL DEFAULT 0,
    payload         JSONB NOT NULL,
    revision        INTEGER NOT NULL DEFAULT 0,
    CONSTRAINT submissions_status
        CHECK (status IN ('submitted', 'evaluating', 'evaluated', 'evaluation_failed')),
    CONSTRAINT submissions_attempt_positive CHECK (attempt >= 1),
    CONSTRAINT submissions_answer_object CHECK (jsonb_typeof(answer) = 'object'),
    CONSTRAINT submissions_process_array CHECK (jsonb_typeof(process) = 'array'),
    CONSTRAINT submissions_payload_object CHECK (jsonb_typeof(payload) = 'object'),
    CONSTRAINT submissions_payload_version
        CHECK (COALESCE(jsonb_typeof(payload -> 'schema_version'), 'missing') = 'number'),
    CONSTRAINT submissions_payload_id CHECK (COALESCE(payload ->> 'id', '') = id),
    CONSTRAINT submissions_payload_learner
        CHECK (COALESCE(payload ->> 'learner_id', '') = learner_id),
    CONSTRAINT submissions_payload_exercise
        CHECK (COALESCE(payload ->> 'exercise_id', '') = exercise_id),
    CONSTRAINT submissions_payload_attempt
        CHECK (COALESCE((payload ->> 'attempt')::INTEGER, -1) = attempt),
    -- 失败必须说清为什么；不是失败就不带失败原因（同一个事实只放一处，ADR-0015）。
    CONSTRAINT submissions_error_message
        CHECK (
            (status = 'evaluation_failed' AND length(trim(error_message)) > 0)
            OR (status <> 'evaluation_failed' AND error_message = '')
        ),
    CONSTRAINT submissions_revision_non_negative CHECK (revision >= 0),
    CONSTRAINT submissions_attempt_unique UNIQUE (learner_id, exercise_id, attempt)
);

CREATE INDEX submissions_learner_idx ON submissions (learner_id, submitted_at DESC);
CREATE INDEX submissions_exercise_idx ON submissions (exercise_id);

COMMIT;
