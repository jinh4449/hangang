"""초안 브랜치마다 새 칼럼의 제목·날짜·글쓴이를 뽑아 drafts.json 으로 낸다.

drafts.sh 가 부른다. build.py 가 이 파일을 보고 「초안 모아보기」 첫 화면을 만든다.

  python3 drafts_list.py <main 파일> <PR번호>=<브랜치 파일>… > drafts.json
"""

import json
import re
import sys

from merge_columns import blocks


def field(block: str, name: str) -> str:
    m = re.search(rf'^  {name}:\s*((?:"(?:[^"\\]|\\.)*"[\s+]*)+),$', block, re.M)
    if not m:
        return ""
    return "".join(json.loads(s) for s in re.findall(r'"(?:[^"\\]|\\.)*"', m.group(1)))


have = set(blocks(open(sys.argv[1], encoding="utf-8").read()))
out = []
for arg in sys.argv[2:]:
    pr, path = arg.split("=", 1)
    for name, text in blocks(open(path, encoding="utf-8").read()).items():
        if name in have:
            continue
        have.add(name)
        out.append({"pr": pr, **{k: field(text, k) for k in ("slug", "title", "summary", "date", "authorKey")}})
json.dump(out, sys.stdout, ensure_ascii=False)
