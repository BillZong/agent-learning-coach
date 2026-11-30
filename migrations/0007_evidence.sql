-- 0007_evidence.sql —— 学习证据（Day 42）
--
-- 沿用 0001 / 0002 / 0003 / 0004 / 0005 / 0006 的三条原则：
--
-- 1. **身份与外键用列，内层形状用 JSONB。** 证据 id 由学习者、提交与知识点推导
--    （可复现）；学习者、课程与知识点归属是跨聚合引用，因此用列 + 外键。
-- 2. **只存事实，不存派生值。** 证据记的是「这次得了多少分、占多大分量」——
--    这些是**事实**；「这份证据该多大影响掌握度」是**解读**（掌握度模型，Day 43），
--    **不存**。
-- 3. **负载必须带 schema_version。**
--
-- **知识点是课程内的身份**（ADR-0016）：主键是 (course_id, id)，因此外键是复合
-- 外键——**课程与知识点必须一起对得上**。

BEGIN;

CREATE TABLE assessment_evidence (
    id            TEXT PRIMARY KEY,
    learner_id    TEXT NOT NULL REFERENCES learners (id) ON DELETE CASCADE,
    course_id     TEXT NOT NULL REFERENCES courses (id) ON DELETE CASCADE,
    point_id      TEXT NOT NULL,
    source        TEXT NOT NULL,
    score         DOUBLE PRECISION NOT NULL,
    weight        DOUBLE PRECISION NOT NULL,
    at            DOUBLE PRECISION NOT NULL DEFAULT 0,
    submission_id TEXT NOT NULL,
    exercise_id   TEXT NOT NULL,
    rubric_id     TEXT NOT NULL DEFAULT '',
    evaluator     TEXT NOT NULL DEFAULT '',
    payload       JSONB NOT NULL,
    revision      INTEGER NOT NULL DEFAULT 0,
    CONSTRAINT assessment_evidence_point
        FOREIGN KEY (course_id, point_id)
        REFERENCES knowledge_points (course_id, id) ON DELETE CASCADE,
    CONSTRAINT assessment_evidence_source
        CHECK (source IN ('diagnosis', 'practice')),
    CONSTRAINT assessment_evidence_score CHECK (score >= 0 AND score <= 1),
    CONSTRAINT assessment_evidence_weight CHECK (weight >= 0 AND weight <= 1),
    CONSTRAINT assessment_evidence_at CHECK (at >= 0),
    CONSTRAINT assessment_evidence_payload_object
        CHECK (jsonb_typeof(payload) = 'object'),
    CONSTRAINT assessment_evidence_payload_version
        CHECK (COALESCE(jsonb_typeof(payload -> 'schema_version'), 'missing') = 'number'),
    CONSTRAINT assessment_evidence_payload_id CHECK (COALESCE(payload ->> 'id', '') = id),
    CONSTRAINT assessment_evidence_payload_learner
        CHECK (COALESCE(payload ->> 'learner_id', '') = learner_id),
    CONSTRAINT assessment_evidence_payload_course
        CHECK (COALESCE(payload ->> 'course_id', '') = course_id),
    CONSTRAINT assessment_evidence_payload_point
        CHECK (COALESCE(payload ->> 'point_id', '') = point_id),
    CONSTRAINT assessment_evidence_revision_non_negative CHECK (revision >= 0)
);

CREATE INDEX assessment_evidence_learner_course_idx
    ON assessment_evidence (learner_id, course_id, at DESC);
CREATE INDEX assessment_evidence_learner_point_idx
    ON assessment_evidence (learner_id, point_id, at DESC);

COMMIT;
