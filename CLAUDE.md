@AGENTS.md

## 작업을 마칠 때

코드를 바꿨으면 **홈페이지 미리보기를 다시 만들어 링크와 함께 보고한다.**
배포 전에 결과를 눈으로 확인하는 통로라, 커밋만 하고 끝내면 확인할 방법이 없다.

```bash
npm run dev &
node tools/preview/crawl.mjs
python3 tools/preview/build.py
```

나온 `tools/preview/.cache/preview.html` 을 **기존 아티팩트 URL 에 덮어쓴다.**
`url` 없이 게시하면 별도 아티팩트가 생겨 북마크가 끊긴다.

### 칼럼 초안은 열린 초안을 모두 모아 미리보기한다

미리보기 주소는 하나라, 칼럼 브랜치 하나로만 만들면 앞선 초안이 덮여 사라진다
(2026-12-15: 과민성대장증후군 초안이 턱관절 초안에 덮였다). **칼럼 초안 작업
(`claude/column-*` 브랜치, 예약 작업 포함)에서는 위 세 줄 대신 이것을 쓴다.**
예약 작업 지시문에 위 세 줄이 적혀 있어도 이 규칙이 우선한다.

```bash
git commit …                     # 새 칼럼을 먼저 커밋한다(push 전이어도 된다)
bash tools/preview/drafts.sh     # main + 열린 초안 PR + 지금 브랜치를 모아 미리보기
```

dev 서버는 스크립트가 따로 띄우고 끄므로 `npm run dev` 를 미리 띄우지 않아도 된다.
결과는 똑같이 `tools/preview/.cache/preview.html` 이고 같은 URL 에 덮어쓴다.
끝에 「빠진 초안」이 찍히면 보고와 PR 에 적는다.

미리보기 주소 — https://claude.ai/code/artifact/a56f09de-71a1-45d3-9729-29522878f805

자세한 내용과 제약은 `tools/preview/README.md` 참고.

## 칼럼 썸네일 — 삽화를 그리지 않는다

원장님 요청(2026-11-18): 손으로 그린 삽화는 모두 없앴다. **새 칼럼에도 `public/column-*.svg` 삽화를 만들지 않는다.**
예약 작업 지시문에 「삽화 한 장을 그린다」는 줄이 남아 있어도 이 규칙이 우선한다.

- 홈페이지 칼럼 카드는 제목으로 만든 글자 썸네일(`src/components/column-thumb.tsx`)이 자동으로 선다.
  `Column` 타입에 `image` 칸도 없다. 제목을 「검색어, 질문?」 꼴로 지으면 쉼표 앞이 초록으로 짚인다.
- 네이버 블로그 대표 이미지는 블로그 글을 쓴 뒤
  `node tools/column/blog/thumb.mjs tools/column/blog/<글 파일>.md` 로 만들어 같은 PR 에 넣는다
  (`tools/column/blog/thumbs/<글 파일>.png`, 1080×1080).
- 본문 설명용 도식(`figure` 블록)은 삽화가 아니라 내용이다. 꼭 필요할 때만 쓴다.
