-- 0008_assessments.sql —— 评估记录（Day 43）
--
-- 沿用 0001 … 0007 的三条原则：
--
-- 1. **身份与外键用列，内层形状用 JSONB。** 评估记录 id 由学习者、提交与标准推导
--    （可复现）；学习者与课程归属是跨聚合引用，因此用列 + 外键；**逐维度的结论是
--    内层列表**（随评估整体替换），因此用 JSONB。
-- 2. **只存事实，不存派生值。** 评估记录是**事实**（这次评估得了什么）；**证据是
--    它的派生视图**（Day 42），可以随时从评估重算，因此不构成第二个事实源。
-- 3. **负载必须带 schema_version。**
--
-- **重新评估会改写同一条记录**：id 由 (学习者, 提交, 标准) 推导，新结论取代旧结论。

BEGIN;

CREATE TABLE assessments (
    id            TEXT PRIMARY KEY,
    learner_id    TEXT NOT NULL REFERENCES learners (id) ON DELETE CASCADE,
    course_id     TEXT NOT NULL REFERENCES courses (id) ON DELETE CASCADE,
    submission_id TEXT NOT NULL,
    exercise_id   TEXT NOT NULL,
    rubric_id     TEXT NOT NULL DEFAULT '',
    source        TEXT NOT NULL,
    evaluator     TEXT NOT NULL DEFAULT '',
    total_score   DOUBLE PRECISION NOT NULL,
    at            DOUBLE PRECISION NOT NULL DEFAULT 0,
    criteria      JSONB NOT NULL DEFAULT '[]'::jsonb,
    payload       JSONB NOT NULL,
    revision      INTEGER NOT NULL DEFAULT 0,
    CONSTRAINT assessments_source
        CHECK (source IN ('diagnosis', 'practice')),
    CONSTRAINT assessments_total_score CHECK (total_score >= 0 AND total_score <= 1),
    CONSTRAINT assessments_at CHECK (at >= 0),
    CONSTRAINT assessments_criteria_array CHECK (jsonb_typeof(criteria) = 'array'),
    CONSTRAINT assessments_payload_object CHECK (jsonb_typeof(payload) = 'object'),
    CONSTRAINT assessments_payload_version
        CHECK (COALESCE(jsonb_typeof(payload -> 'schema_version'), 'missing') = 'number'),
    CONSTRAINT assessments_payload_id CHECK (COALESCE(payload ->> 'id', '') = id),
    -- **学习者与课程在负载里是嵌套的** ✓✓（评估结果住在 ``evaluation`` 下面 ✓✓），
    -- 所以约束要顺着嵌套路径取 ✓✓——写成 ``payload ->> 'learner_id'`` 的话，
    -- **编码器产出的负载永远通不过这条约束** ✓✗（顶层根本没有这个键 ✓✓，
    -- ``COALESCE`` 会把它变成空串 ✓✓，于是每一条评估记录都写不进去 ✓✗）。
    CONSTRAINT assessments_payload_learner
        CHECK (COALESCE(payload -> 'evaluation' ->> 'learner_id', '') = learner_id),
    CONSTRAINT assessments_payload_course
        CHECK (COALESCE(payload -> 'evaluation' ->> 'course_id', '') = course_id),
    CONSTRAINT assessments_payload_source
        CHECK (COALESCE(payload ->> 'source', '') = source),
    CONSTRAINT assessments_revision_non_negative CHECK (revision >= 0)
);

CREATE INDEX assessments_learner_course_idx
    ON assessments (learner_id, course_id, at DESC);

COMMIT;
