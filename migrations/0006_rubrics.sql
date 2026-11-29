-- 0006_rubrics.sql —— 评分标准（Day 40）
--
-- 沿用 0001 / 0002 / 0003 / 0004 / 0005 的三条原则：
--
-- 1. **身份与外键用列，内层形状用 JSONB。** 评分标准 id 由课程与题目推导
--    （可复现）；课程与题目归属是跨聚合引用，因此用列 + 外键；**维度与档位是内层
--    列表**（随评分标准整体替换），因此用 JSONB。
-- 2. **只存事实，不存派生值。** 维度权重之和为 1 是**不变量**，由领域层校验
--    （ADR-0026 的硬要求），库里不再存一份「总和」；总分是算出来的，不存。
-- 3. **负载必须带 schema_version。**
--
-- **一份题只有一份评分标准**：id 由 (course_id, exercise_id) 推导，因此改内容是
-- **替换**同一条记录（更新是整体替换，ADR-0025），不是多出一条。

BEGIN;

CREATE TABLE rubrics (
    id          TEXT PRIMARY KEY,
    course_id   TEXT NOT NULL REFERENCES courses (id) ON DELETE CASCADE,
    exercise_id TEXT NOT NULL REFERENCES exercises (id) ON DELETE CASCADE,
    structure   TEXT NOT NULL,
    level       TEXT NOT NULL,
    criteria    JSONB NOT NULL DEFAULT '[]'::jsonb,
    payload     JSONB NOT NULL,
    revision    INTEGER NOT NULL DEFAULT 0,
    CONSTRAINT rubrics_structure
        CHECK (structure IN ('analytic', 'holistic', 'atomic')),
    CONSTRAINT rubrics_level CHECK (level IN ('output', 'process')),
    CONSTRAINT rubrics_criteria_array CHECK (jsonb_typeof(criteria) = 'array'),
    CONSTRAINT rubrics_payload_object CHECK (jsonb_typeof(payload) = 'object'),
    CONSTRAINT rubrics_payload_version
        CHECK (COALESCE(jsonb_typeof(payload -> 'schema_version'), 'missing') = 'number'),
    CONSTRAINT rubrics_payload_id CHECK (COALESCE(payload ->> 'id', '') = id),
    CONSTRAINT rubrics_payload_course
        CHECK (COALESCE(payload ->> 'course_id', '') = course_id),
    CONSTRAINT rubrics_payload_exercise
        CHECK (COALESCE(payload ->> 'exercise_id', '') = exercise_id),
    CONSTRAINT rubrics_revision_non_negative CHECK (revision >= 0)
);

CREATE INDEX rubrics_exercise_idx ON rubrics (exercise_id);
CREATE INDEX rubrics_course_idx ON rubrics (course_id);

COMMIT;
