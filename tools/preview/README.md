# 홈페이지 미리보기 만들기

49개 페이지를 **아티팩트 한 장**으로 묶어 배포 없이 확인할 수 있게 한다.
링크 하나로 전체 사이트를 열람하고, 우측 하단 드롭다운으로 페이지를 옮긴다.

## 쓰는 법

```bash
npm run dev &                      # 미리보기는 실행 중인 서버를 크롤한다
node tools/preview/crawl.mjs       # 렌더된 HTML + CSS 수집 → .cache/crawl.json
python3 tools/preview/build.py     # 폰트 서브셋 + 조립 → .cache/preview.html
```

나온 `.cache/preview.html` 을 아티팩트로 게시한다. **항상 같은 URL 에 덮어써야**
북마크가 유지된다 — 새로 게시하면 별도 아티팩트가 생긴다.

### 열린 칼럼 초안을 모두 모아 보기

```bash
bash tools/preview/drafts.sh              # 열린 초안 PR 을 gh 로 찾아 모은다
bash tools/preview/drafts.sh <브랜치>…    # 브랜치를 직접 넘긴다
```

칼럼 초안은 merge 전까지 각자 브랜치에만 있어서, 브랜치 하나로 미리보기를 만들면
같은 URL 의 앞선 초안이 덮인다. 이 스크립트는 임시 작업 트리에 main, 열린 초안 PR,
지금 브랜치의 로컬 커밋을 모두 합친 뒤 dev 서버(포트 3100)를 띄워 크롤한다.
첫 화면에는 초안을 주별로 묶은 「초안 모아보기」가 선다(`drafts_list.py` → `build.py`).
아무것도 push 하지 않고, 결과는 위와 같은 `.cache/preview.html` 에 놓는다.

- `questions.ts` 는 줄 단위로 합치면 칼럼 상수 사이의 `};` 가 사라져서
  `merge_columns.py` 가 브랜치마다 새 `const …: Column` 덩어리를 통째로 떼어 모은다.
  이미 main 에 있는 칼럼을 고친 내용은 담지 않는다.
- 나머지 파일이 겹치면 먼저 합친 쪽을 남긴다(`-X ours`). 그래도 합쳐지지 않는
  브랜치는 「빠진 초안」으로 알려 준다.
- `node_modules` 는 하드 링크로 복사한다. Turbopack 이 작업 트리 밖을 가리키는
  심볼릭 링크를 거부하기 때문이다.

특정 페이지만 볼 때는 경로를 직접 넘긴다.

```bash
node tools/preview/crawl.mjs '["/","/cost","/reservation"]'
```

## 필요한 것

| | 설치 |
|---|---|
| playwright-core | `npm i -D playwright-core` (크로미움 경로는 `PLAYWRIGHT_CHROMIUM`) |
| fonttools · brotli | `pip install fonttools brotli` |

`PREVIEW_ORIGIN` 으로 서버 주소를 바꿀 수 있다. 기본값은 `http://localhost:3000`.

## 알아둘 제약

- **지도 iframe 은 뜨지 않는다.** 아티팩트 CSP 가 외부 프레임을 막아서, 자리에
  안내 문구만 남긴다. 실제 사이트에서는 정상 표시된다.
- **모바일 토글은 없다.** CSS 미디어 쿼리는 컨테이너가 아니라 실제 뷰포트 폭을
  읽어서, 무대를 좁혀도 모바일 레이아웃이 발동하지 않는다. 브라우저 창을
  좁혀서 확인한다.
- **정지 화면이다.** 스크롤 리빌과 진입 애니메이션은 최종 상태로 굳혀서 담는다.
- 폰트는 실제 쓰인 글자만 남긴다. 통째로 담으면 6MB 가 넘는다 (지금 약 1.6MB).

## 왜 이렇게 만들었나

한때 미리보기 무대가 `width:1280px` 로 고정돼 있어서, 넓은 화면에서 오른쪽이
비어 보였다. 사이트 코드가 아니라 껍데기의 문제라 아무리 고쳐도 그 화면은
바뀌지 않았다. 그래서 지금은 **껍데기가 폭을 일절 잡지 않는다.**
