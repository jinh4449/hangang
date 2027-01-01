#!/usr/bin/env bash
# 열린 칼럼 초안 PR 을 모두 모은 미리보기를 만든다.
#
# 예약 작업마다 자기 브랜치로만 미리보기를 만들면, 다음 작업이 같은 URL 에
# 덮어써서 앞 초안이 사라진다(2026-12-15 과민성대장증후군 → 턱관절로 덮임).
# 그래서 main + 열린 초안 브랜치를 임시 작업 트리에 모두 합쳐 크롤한다.
# 아무것도 push 하지 않는다. 결과는 tools/preview/.cache/preview.html.
#
#   bash tools/preview/drafts.sh            # 열린 초안 PR 을 gh 로 찾는다
#   bash tools/preview/drafts.sh <브랜치>…  # 브랜치를 직접 넘긴다
#
# 지금 브랜치(main 이 아니면)는 push 전이라도 로컬 커밋 그대로 넣는다.
# 커밋하지 않은 수정은 들어가지 않으니 먼저 커밋한다.
set -euo pipefail

SKIPPED=()
SELF=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
REPO=$(git rev-parse --show-toplevel)
cd "$REPO"
PORT=${PREVIEW_PORT:-3100}
WT=$(mktemp -d "${TMPDIR:-/tmp}/hangang-drafts.XXXXXX")
cleanup() {
  [[ -n "${DEV_PID:-}" ]] && kill -- "-$DEV_PID" 2>/dev/null || true
  git worktree remove --force "$WT" 2>/dev/null || true
  rm -f "$WT.dev.log"
}
trap cleanup EXIT

if [[ $# -gt 0 ]]; then
  BRANCHES=("$@")
else
  BRANCHES=()
fi
# 목록을 못 받으면 초안이 빠진 미리보기가 조용히 나가므로 여기서 멈춘다
declare -A PR=()
LIST=$(gh api "repos/jinh4449/hangang/pulls?state=open&base=main&per_page=100" \
  --jq '.[] | select((.head.ref | startswith("claude/column-")) or (.title | startswith("[칼럼 초안]"))) | "\(.head.ref) \(.number)"' | sort)
while read -r b n; do
  [[ -z "$b" ]] && continue
  PR[$b]=$n
  [[ $# -eq 0 ]] && BRANCHES+=("$b")
done <<<"$LIST"

git fetch -q origin main
git worktree add -q --detach "$WT" origin/main

# 합칠 git 참조. 지금 브랜치는 원격 사본 대신 로컬 HEAD 를 쓴다
CUR=$(git branch --show-current)
REFS=() NAMES=()
for b in "${BRANCHES[@]}"; do
  [[ "$b" == "$CUR" ]] && continue
  git fetch -q origin "+refs/heads/$b:refs/remotes/origin/$b" || { SKIPPED+=("$b(가져오기 실패)"); continue; }
  REFS+=("origin/$b") NAMES+=("$b")
done
if [[ -n "$CUR" && "$CUR" != main ]]; then
  REFS+=("$(git rev-parse HEAD)") NAMES+=("$CUR")
fi

MERGED=() MERGED_REFS=() 
for i in "${!REFS[@]}"; do
  ref=${REFS[$i]} b=${NAMES[$i]}
  # 겹치는 곳(questions.ts 끝, topics.md 표 등)은 앞서 합친 쪽을 남긴다.
  # questions.ts 는 아래에서 칼럼 단위로 다시 짓는다.
  if git -C "$WT" -c user.name=preview -c user.email=preview@localhost \
      merge -q --no-edit -X ours "$ref" >/dev/null 2>&1; then
    MERGED+=("$b") MERGED_REFS+=("$ref")
  else
    git -C "$WT" merge --abort 2>/dev/null || true
    SKIPPED+=("$b(충돌)")
  fi
done

# 줄 단위 병합은 칼럼 상수 사이의 `};` 를 잃으므로, 칼럼은 덩어리째 모은다
Q=src/content/column/questions.ts
FILES=() LISTED=()
git show "origin/main:$Q" > "$WT.main.ts"
for i in "${!MERGED_REFS[@]}"; do
  git show "${MERGED_REFS[$i]}:$Q" > "$WT.col$i.ts"
  FILES+=("$WT.col$i.ts") LISTED+=("${PR[${MERGED[$i]}]:-}=$WT.col$i.ts")
done
# 도구는 이 스크립트 옆의 것을 쓴다. main 에 아직 없어도 같은 결과가 나온다
cp "$SELF"/{crawl.mjs,build.py} "$WT/tools/preview/"
mkdir -p "$WT/tools/preview/.cache"
python3 "$SELF/drafts_list.py" "$WT.main.ts" "${LISTED[@]}" > "$WT/tools/preview/.cache/drafts.json"
python3 "$SELF/merge_columns.py" "$WT.main.ts" "${FILES[@]}" > "$WT/$Q"
rm -f "$WT.main.ts" "${FILES[@]}"

# Turbopack 은 작업 트리 밖을 가리키는 심볼릭 링크를 거부한다. 하드 링크 사본은 공간을 거의 쓰지 않는다
cp -al "$REPO/node_modules" "$WT/node_modules"
setsid bash -c "cd '$WT' && exec npx next dev -p $PORT" >"$WT.dev.log" 2>&1 &
DEV_PID=$!
for _ in $(seq 1 90); do
  curl -s -o /dev/null -w '%{http_code}' "http://localhost:$PORT/" 2>/dev/null | grep -q 200 && break
  sleep 2
done

# 옛 초안의 `image` 칸처럼 타입에 없는 값은 dev 서버에서는 무시되므로 tsc 로 막지 않는다.
# 대신 칼럼 목록이 실제로 뜨는지 본다.
CODE=$(curl -s -o /dev/null -w '%{http_code}' "http://localhost:$PORT/column" || true)
if [[ "$CODE" != 200 ]]; then
  echo "/column 이 $CODE 로 응답합니다. dev 서버 기록:" >&2; tail -40 "$WT.dev.log" >&2; exit 1
fi

PREVIEW_ORIGIN="http://localhost:$PORT" node "$WT/tools/preview/crawl.mjs" >/dev/null
python3 "$WT/tools/preview/build.py" | tail -1
mkdir -p "$REPO/tools/preview/.cache"
cp "$WT/tools/preview/.cache/preview.html" "$REPO/tools/preview/.cache/preview.html"

python3 - "$WT/tools/preview/.cache/drafts.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
print(f"모은 초안 {len(d)}편: " + ", ".join(f"#{x['pr'] or '-'} {x['title']}" for x in d))
PY
if [[ ${#SKIPPED[@]} -gt 0 ]]; then echo "빠진 초안: ${SKIPPED[*]}"; fi
echo "→ $REPO/tools/preview/.cache/preview.html"
