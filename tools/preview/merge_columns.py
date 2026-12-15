"""여러 초안 브랜치의 새 칼럼을 main 의 questions.ts 하나에 모은다.

drafts.sh 가 부른다. git 의 줄 단위 병합으로는 칼럼 상수 사이의 `};` 줄이
겹쳐 사라지므로, 브랜치마다 main 에 없는 `const 이름: Column = { … };` 덩어리를
통째로 떼어 main 파일의 QUESTION_COLUMNS 앞에 붙이고 배열에 이름을 더한다.
이미 main 에 있는 칼럼을 고친 내용은 담지 않는다(새 칼럼 미리보기용).

  python3 merge_columns.py <main 파일> <브랜치 파일>… > questions.ts
"""

import re
import sys

BLOCK = re.compile(r"^const (\w+): Column = \{\n.*?^\};\n", re.S | re.M)
MARKER = "/** 질문형 칼럼."
ARRAY_END = re.compile(r"(export const QUESTION_COLUMNS: Column\[\] = \[\n(?:.*\n)*?)(\];)")


def blocks(text: str) -> dict[str, str]:
    return {m.group(1): m.group(0) for m in BLOCK.finditer(text)}


def main() -> None:
    base = open(sys.argv[1], encoding="utf-8").read()
    have = set(blocks(base))
    added: dict[str, str] = {}
    for path in sys.argv[2:]:
        for name, text in blocks(open(path, encoding="utf-8").read()).items():
            if name not in have and name not in added:
                added[name] = text
    if not added:
        sys.stdout.write(base)
        return
    out = base.replace(MARKER, "".join(t + "\n" for t in added.values()) + MARKER, 1)
    names = "".join(f"  {n},\n" for n in added)
    out = ARRAY_END.sub(lambda m: m.group(1) + names + m.group(2), out, count=1)
    sys.stdout.write(out)
    print(f"새 칼럼 {len(added)}편: {', '.join(added)}", file=sys.stderr)


if __name__ == "__main__":
    main()
