-- 复习历史 ✓✓
--
-- **身份是（学习者, 课程）这一对** ✓✓--**和进度一个形状** ✓✓（ADR-0018 ✓✓）✓✓。
--
-- **历史整块存一个 JSONB 文档** ✓✓--**领域层是整块替换** ✓✓--**拆成一行一条
-- 就得引入 diff 机制** ✗✗ ✓✓（**同 learning_progress** ✓✓）✓✓。
--
-- **间隔不在表里** ✓✓--**间隔是算出来的** ✓✓（ADR-0015 ✓✓）✓✓。
CREATE TABLE IF NOT EXISTS review_histories (
    learner_id TEXT NOT NULL REFERENCES learners (id) ON DELETE CASCADE,
    course_id TEXT NOT NULL REFERENCES courses (id) ON DELETE CASCADE,
    payload JSONB NOT NULL,
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    PRIMARY KEY (learner_id, course_id)
);

-- **按学习者查历史** ✓✓--**「这个学习者的复习历史」是常见的读法** ✓✓ ✓✓。
CREATE INDEX IF NOT EXISTS review_histories_learner_idx
    ON review_histories (learner_id);
