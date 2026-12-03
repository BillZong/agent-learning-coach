-- 扩展先装，schema 后建 ✓✓
--
-- **pgvector 是 schema 的一部分** ✓✓--**向量列依赖它** ✗✗ ✓✓。
-- **它排在最前面** ✓✓--**文件名按序执行** ✓✓（**迁移按序号跑** ✓✓）✓✓。
--
-- **``IF NOT EXISTS``** ✓✓--**重复执行不报错** ✓✓--**本地与容器都跑同一批文件**
-- ✓✓ ✓✓。
CREATE EXTENSION IF NOT EXISTS vector;
