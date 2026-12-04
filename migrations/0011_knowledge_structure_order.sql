-- 0011_knowledge_structure_order.sql —— 知识结构的声明顺序（Day 68 补）
--
-- **为什么补这一列** ✓✓：0001 把课程的结构规范化成了 ``knowledge_points`` 与
-- ``knowledge_relations`` 两张表 ✓✓--**好查、好建外键** ✓✓。**但规范化把顺序弄丢了**
-- ✗✗--**主键是 (course_id, id)** ✗✗，**「按 id 排序」不是「按作者声明的顺序排序」**
-- ✗✗ ✗✗。
--
-- **顺序是领域事实，不是显示细节** ✓✓：知识点集合的顺序决定**并列时谁先谁后**
-- （``KnowledgeStructure`` 的拓扑序对同一批就绪的点是稳定的）✗✗--**顺序变了，学习
-- 顺序就变了** ✗✗ ✗✗。**它必须存下来** ✓✓。
--
-- **关系也要顺序** ✓✓--**结构的相等性按元组比** ✗✗--**顺序不同的两份结构不是同一份**
-- ✗✗ ✗✗。
--
-- **为什么不给课程加一个负载列** ✗✗--**那会把规范化又变回 JSONB** ✗✗--**知识点要能被
-- 连接与索引** ✓✓（0001 §7 ✓✓）✓✓。**顺序用一列整数补回来** ✓✓--**规范化与顺序
-- 两头都要** ✓✓ ✓✓。
--
-- **默认值 0** ✓✓--**已有的行没有声明顺序** ✗✗--**它们按 id 排** ✓✓--**新写的行
-- 带真实序号** ✓✓ ✓✓。

BEGIN;

ALTER TABLE knowledge_points
    ADD COLUMN ordinal INTEGER NOT NULL DEFAULT 0;

ALTER TABLE knowledge_relations
    ADD COLUMN ordinal INTEGER NOT NULL DEFAULT 0;

-- 声明顺序是查询的一部分 ✓✓--**「这个课程按什么顺序讲」** ✓✓ ✓✓。
CREATE INDEX knowledge_points_order_idx ON knowledge_points (course_id, ordinal);
CREATE INDEX knowledge_relations_order_idx ON knowledge_relations (course_id, ordinal);

COMMIT;
