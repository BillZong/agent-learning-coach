-- 0004_exercises.sql -- 练习（Day 37）
--
-- 沿用 0001 / 0002 / 0003 的三条原则:
--
-- 1. **身份与外键用列,内层形状用 JSONB。** 练习 id 是身份;课程归属是跨聚合
--    引用,因此用列 + 外键;**选项与考点映射是内层列表**(随练习整体替换),因此
--    用 JSONB——与 0002 的 `course_documents.point_ids` 同一个理由 ✓✓。
-- 2. **只存事实,不存派生值。** 考点权重之和为 1 是**不变量**,由领域层校验
--    (ADR-0026 的硬要求),库里不再存一份「总和」✓。
-- 3. **负载必须带 schema_version。**
--
-- **为什么没有 `exercise_knowledge` 表**:考点映射是练习的**内层形状**(它没有
-- 独立生命周期,随练习整体替换),不是跨聚合引用——知识点虽然有表,但映射的
-- 归属是练习 ✓。按 0002 的先例,内层列表留在 JSONB 里 ✓✓。
--
-- **代价**:「哪些练习考这个知识点」只能扫表过滤 ✓——量大了要加 GIN 索引
-- (0002 的 `point_ids` 也是同样处境 ✓)。
BEGIN;

CREATE TABLE exercises (
    id          TEXT PRIMARY KEY,
    course_id   TEXT NOT NULL REFERENCES courses (id) ON DELETE CASCADE,
    type        TEXT NOT NULL,
    prompt      TEXT NOT NULL,
    difficulty  TEXT NOT NULL,
    knowledge   JSONB NOT NULL DEFAULT '[]'::jsonb,
    choices     JSONB NOT NULL DEFAULT '[]'::jsonb,
    correct_choices JSONB NOT NULL DEFAULT '[]'::jsonb,
    expected_answer TEXT NOT NULL DEFAULT '',
    language    TEXT NOT NULL DEFAULT '',
    starter_code TEXT NOT NULL DEFAULT '',
    payload     JSONB NOT NULL,
    revision    INTEGER NOT NULL DEFAULT 0,
    CONSTRAINT exercises_type
        CHECK (type IN ('choice', 'short_answer', 'code', 'open')),
    CONSTRAINT exercises_difficulty
        CHECK (difficulty IN ('basic', 'intermediate', 'advanced')),
    CONSTRAINT exercises_knowledge_array CHECK (jsonb_typeof(knowledge) = 'array'),
    CONSTRAINT exercises_choices_array CHECK (jsonb_typeof(choices) = 'array'),
    CONSTRAINT exercises_correct_choices_array
        CHECK (jsonb_typeof(correct_choices) = 'array'),
    CONSTRAINT exercises_payload_object CHECK (jsonb_typeof(payload) = 'object'),
    CONSTRAINT exercises_payload_version
        CHECK (COALESCE(jsonb_typeof(payload -> 'schema_version'), 'missing') = 'number'),
    CONSTRAINT exercises_payload_id CHECK (COALESCE(payload ->> 'id', '') = id),
    CONSTRAINT exercises_payload_course
        CHECK (COALESCE(payload ->> 'course_id', '') = course_id),
    CONSTRAINT exercises_revision_non_negative CHECK (revision >= 0)
);

CREATE INDEX exercises_course_idx ON exercises (course_id);

COMMIT;
