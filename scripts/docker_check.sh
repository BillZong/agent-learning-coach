#!/usr/bin/env bash
# 部署验收：**在真实的容器里验一遍** ✓✓--**起得来、发得出、数据活得过重启** ✓✓。
#
# **为什么要有这个脚本** ✓✓--**CI 里的那一步不该只有 CI 会跑** ✗✗ ✗✗--**本地要能
# 自己验** ✗✗ ✗✗ ✓✓--**同一个脚本，CI 与本地跑的是同一件事** ✓✓ ✓✓。
#
# **它验四件事** ✓✓：
# 1. **镜像起得来** ✓✓--**Linux 上起不来就是没交付** ✗✗ ✗✗ ✓✓；
# 2. **迁移跑过了** ✓✓--**表说了算** ✗✗ ✗✗ ✓✓；
# 3. **数据存在数据库里** ✓✓--**「在内存里」不是部署** ✗✗ ✗✗ ✓✓；
# 4. **数据活过重启** ✓✓--**「核心业务状态能够持久化」这句验收标准** ✓✓ ✓✓。
#
# **怎么跑** ✓✓：
# ```bash
# make docker-check          # 起 → 验 → 拆 ✓✓
# KEEP=1 make docker-check   # 验完不拆，自己接着看 ✓✓
# ```

set -euo pipefail

cd "$(dirname "$0")/.."

BASE_URL="http://127.0.0.1:8000"
KEEP="${KEEP:-0}"

say() {
  printf '\n=== %s ===\n' "$1"
}

cleanup() {
  status=$?
  if [ "$status" != "0" ]; then
    # **失败就留着** ✗╗ ✗╗ ✗╗ ✗╗--**日志还在才查得出来** ✗╗ ✗╗ ✗╗ ✗╗ ✓✓。
    say "失败——容器留着，日志在下面"
    docker compose logs >&2 || true
    return
  fi
  if [ "$KEEP" != "1" ]; then
    say "拆掉"
    docker compose down -v > /dev/null 2>&1 || true
  else
    say "保留（KEEP=1）"
  fi
}
trap cleanup EXIT

say "构建镜像"
docker compose build api

say "起整栈"
docker compose up -d

say "等数据库"
for _ in $(seq 1 30); do
  if docker compose exec -T db pg_isready -U aglc -d rag > /dev/null 2>&1; then
    break
  fi
  sleep 2
done
docker compose exec -T db pg_isready -U aglc -d rag

say "等 API"
for _ in $(seq 1 30); do
  if curl -fsS "$BASE_URL/health" > /dev/null 2>&1; then
    break
  fi
  sleep 2
done
curl -fsS "$BASE_URL/health"
echo

say "数据存在数据库里"
health=$(curl -fsS "$BASE_URL/health")
case "$health" in
  *'"storage":"postgres"'*) echo "✓ 数据在 PostgreSQL 里" ;;
  *)
    echo "✗ 数据不在 PostgreSQL 里：$health" >&2
    exit 1
    ;;
esac

say "迁移跑过了"
# **逐张对照迁移文件建出来的表** ✗✗--**只看一张表等于其余的都不管** ✗✗ ✓✓。
# **表名以迁移文件为准** ✓✓--**不在脚本里另抄一份** ✗✗--**抄的那份会漂** ✗✗ ✓✓。
expected=$(grep -ihE 'CREATE TABLE( IF NOT EXISTS)? [a-z_]+' migrations/*.sql \
  | sed -E 's/.*CREATE TABLE( IF NOT EXISTS)? ([a-z_]+).*/\2/' \
  | sort -u)
actual=$(docker compose exec -T db psql -U aglc -d rag -tAc \
  "SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename")
missing=""
for table in $expected; do
  if ! printf '%s\n' "$actual" | grep -qx "$table"; then
    missing="$missing $table"
  fi
done
if [ -n "$missing" ]; then
  echo "✗ 迁移建出来的表少了：$missing" >&2
  docker compose exec -T db psql -U aglc -d rag -c '\dt' >&2
  exit 1
fi
echo "✓ $(printf '%s\n' "$expected" | wc -l | tr -d ' ') 张表都在"

say "版本表记着每一个版本"
# **版本表是「跑到哪儿了」的权威** ✓✓--**表在不算迁移跑过** ✗✗ ✓✓。
# **版本号两边的写法不一样** ✓✓--**版本表里是整数（0、1、12）** ✗✗--**文件名里是
# 四位补零（0000、0001、0012）** ✗✗--**直接比字符串永远对不上** ✗✗ ✗✗ ✓✓。
# **归一化写在一个地方** ✓✓--**它错过一次** ✗✗--**两边各写一遍就会有一处忘改**
# ✗✗ ✓✓。
# shellcheck source=scripts/migration_versions.sh
. scripts/migration_versions.sh
applied=$(docker compose exec -T db psql -U aglc -d rag -tAc \
  "SELECT version FROM schema_migrations ORDER BY version" | tr -d ' ' | pad_versions)
files=$(file_versions migrations)
if [ "$applied" != "$files" ]; then
  echo "✗ 版本表与迁移文件对不上" >&2
  echo "  版本表：$applied" >&2
  echo "  文件：  $files" >&2
  exit 1
fi
echo "✓ $(printf '%s\n' "$files" | wc -w | tr -d ' ') 个版本都记着"

say "已有数据库能拿到新迁移"
# **这是 P0-D 的正题** ✓✓--**已有库不是「空数据目录首次初始化」** ✗✗--**它拿不到
# initdb.d 跑的迁移** ✗✗--**现在它靠版本表拿到** ✓✓ ✓✓。
probe=$(mktemp -d)
# **容器里的用户读不到 700 的目录** ✗✗--**权限放开** ✓✓ ✓✓。
chmod 755 "$probe"
cp migrations/*.sql "$probe/"
cat > "$probe/9999_docker_check_probe.sql" <<'SQL'
CREATE TABLE IF NOT EXISTS docker_check_probe (id TEXT PRIMARY KEY);
SQL
docker compose run --rm -v "$probe:/app/migrations:ro" migrate > /dev/null
probe_version=$(docker compose exec -T db psql -U aglc -d rag -tAc \
  "SELECT count(*) FROM schema_migrations WHERE version = 9999" | tr -d ' ')
probe_table=$(docker compose exec -T db psql -U aglc -d rag -tAc \
  "SELECT count(*) FROM pg_tables WHERE schemaname = 'public' AND tablename = 'docker_check_probe'" \
  | tr -d ' ')
rm -rf "$probe"
if [ "$probe_version" != "1" ] || [ "$probe_table" != "1" ]; then
  echo "✗ 已有数据库没有拿到新迁移（版本表 $probe_version、表 $probe_table）" >&2
  exit 1
fi
echo "✓ 已有库跑完新迁移"

say "再跑一次不做事"
# **升级必须幂等** ✓✓--**否则每次部署都要人操心** ✗✗ ✓✓。
before=$(docker compose exec -T db psql -U aglc -d rag -tAc \
  "SELECT count(*) FROM schema_migrations" | tr -d ' ')
docker compose run --rm migrate > /dev/null
after=$(docker compose exec -T db psql -U aglc -d rag -tAc \
  "SELECT count(*) FROM schema_migrations" | tr -d ' ')
if [ "$before" != "$after" ]; then
  echo "✗ 迁移不幂等（$before -> $after）" >&2
  exit 1
fi
echo "✓ 再跑一次什么都没变"

say "界面发得出来"
# **六个页面各验一次** ✗✗--**只验一个页面等于其余五个没验** ✗✗ ✓✓。
for page in index:学习台 diagnosis:诊断 plan:学习计划 progress:学习进度 \
  session:学习交互 dashboard:学习看板; do
  file="${page%%:*}"
  title="${page##*:}"
  if ! curl -fsS "$BASE_URL/ui/$file.html" | grep -q "$title"; then
    echo "✗ 界面页 $file.html 发不出来（找不到「$title」）" >&2
    exit 1
  fi
done
echo "✓ 六个界面页都在"

say "登记一个学习者"
body=$(curl -fsS -X POST "$BASE_URL/api/v1/learners" \
  -H 'Content-Type: application/json' \
  -d '{"name":"小林","background":["有 Python 经验"]}')
id=$(printf '%s' "$body" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
key=$(printf '%s' "$body" | python3 -c 'import json,sys; print(json.load(sys.stdin)["api_key"])')
echo "✓ 登记了 $id"

say "错的凭证读不到"
# **反向打一次鉴权** ✗✗--**全程用刚拿到的正确 key 等于没验过鉴权** ✗✗ ✓✓。
status=$(curl -sS -o /dev/null -w '%{http_code}' \
  "$BASE_URL/api/v1/learners/$id" -H "Authorization: Bearer wrong-key")
if [ "$status" != "401" ]; then
  echo "✗ 错的凭证拿到了 $status（应该是 401）" >&2
  exit 1
fi
echo "✓ 错的凭证是 401"

say "重启容器"
docker compose restart api

say "重启后读得回来"
for _ in $(seq 1 30); do
  if curl -fsS "$BASE_URL/api/v1/learners/$id" -H "Authorization: Bearer $key" \
    | grep -q "$id"; then
    echo "✓ 数据活过了重启"
    exit 0
  fi
  sleep 2
done
echo "✗ 重启后读不回来——数据没活过重启" >&2
docker compose logs api >&2
exit 1
