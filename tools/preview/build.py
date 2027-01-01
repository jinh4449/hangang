"""크롤한 페이지를 아티팩트로 올릴 단일 HTML 한 장으로 묶는다.

    python3 tools/preview/build.py

crawl.mjs 가 만든 .cache/crawl.json 을 읽어 .cache/preview.html 을 낸다.

주의할 점 두 가지.
  - 미리보기 껍데기는 폭을 잡지 않는다. 페이지가 제 반응형 규칙대로 화면을
    다 써야 한다. 무대를 고정폭으로 두면 넓은 화면에서 한쪽이 비어 보인다.
  - 폰트는 실제 쓰인 글자만 남겨 심는다. 통째로 넣으면 6MB가 넘는다.
"""

import base64
import html as html_mod
import io
import json
import re
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import unquote

from fontTools import subset

HERE = Path(__file__).parent
CACHE = HERE / ".cache"
ROOT = HERE.parent.parent
FONT_DIR = ROOT / "node_modules/pretendard/dist/web/static/woff2"

WEIGHTS = {400: "Regular", 500: "Medium", 600: "SemiBold", 700: "Bold", 800: "ExtraBold", 900: "Black"}

data = json.loads((CACHE / "crawl.json").read_text())
css, pages = data["css"], data["pages"]

# ── 초안 모아보기 ─────────────────────────────────────────
# drafts.sh 가 drafts.json 을 남겼을 때만 붙는다. 주별로 묶어 첫 화면에 세운다
DRAFTS = "/drafts"
AUTHORS = {"lee": "이진희", "wang": "왕소정"}


def drafts_page(items: list[dict]) -> str:
    esc = html_mod.escape
    weeks: dict[date, list[dict]] = {}
    for d in sorted(items, key=lambda x: x["date"], reverse=True):
        day = date.fromisoformat(d["date"])
        weeks.setdefault(day - timedelta(days=day.weekday()), []).append(d)
    out = [f"<main class='pv-drafts'><h1>검수를 기다리는 칼럼 {len(items)}편</h1>"
           "<p>제목을 누르면 실제 홈페이지 모습으로 읽을 수 있습니다. 올릴 글의 번호를 알려 주세요.</p>"]
    for monday, group in weeks.items():
        end = monday + timedelta(days=6)
        out.append(f"<h2>{monday.year}년 {monday.month}월 {monday.day}일 ~ {end.month}월 {end.day}일</h2><ul>")
        for d in group:
            n = esc(d["pr"])
            pr = f'<a class="pv-pr" href="https://github.com/jinh4449/hangang/pull/{n}" target="_blank" rel="noopener">#{n}</a>' if n else ""
            who = esc(AUTHORS.get(d["authorKey"], d["authorKey"]))
            out.append(f'<li>{pr}<a href="/column/{esc(d["slug"])}"><b>{esc(d["title"])}</b>'
                       f'<span>{esc(d["summary"])}</span><small>{who} 원장 · {d["date"].replace("-", ".")}</small></a></li>')
        out.append("</ul>")
    return "".join(out) + "</main>"


drafts_file = CACHE / "drafts.json"
drafts = json.loads(drafts_file.read_text()) if drafts_file.is_file() else []
if drafts:
    pages.insert(0, {"route": DRAFTS, "body": drafts_page(drafts)})

# ── 실제로 쓰인 글자만 모은다 ─────────────────────────────────
text = "".join(p["body"] for p in pages)
chars = set(text)
# 눈에 안 띄는 자리에서 두부가 뜨지 않도록 기본 라틴은 통째로 넣는다
chars |= {chr(c) for c in range(0x20, 0x7F)}
unicodes = sorted(ord(c) for c in chars if ord(c) > 31)
print(f"글자 {len(unicodes)}자")

# ── 그 글자만 남기고 폰트를 깎는다 ────────────────────────────
faces = []
for weight, name in WEIGHTS.items():
    src = FONT_DIR / f"Pretendard-{name}.woff2"
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.desubroutinize = True
    opts.layout_features = ["kern", "liga", "calt"]
    opts.notdef_outline = False
    font = subset.load_font(str(src), opts)
    subsetter = subset.Subsetter(options=opts)
    subsetter.populate(unicodes=unicodes)
    subsetter.subset(font)
    buf = io.BytesIO()
    subset.save_font(font, buf, opts)
    font.close()
    raw = buf.getvalue()
    print(f"  {weight:>3} {src.stat().st_size // 1024:>4}KB → {len(raw) // 1024:>3}KB")
    faces.append(
        "@font-face{font-family:Pretendard;font-style:normal;font-display:swap;"
        f"font-weight:{weight};"
        f"src:url(data:font/woff2;base64,{base64.b64encode(raw).decode()}) format('woff2')}}"
    )

# ── 로컬 서버를 가리키는 참조를 걷어낸다 ──────────────────────
css = re.sub(r"@font-face\s*\{[^}]*\}", "", css)
css = re.sub(r"url\((['\"]?)(?:https?://localhost:\d+)?/_next/[^)]*\)", "url()", css)
# Outfit(next/font)은 구글 폰트로 대체한다. 아티팩트가 허용하는 유일한 외부 호스트다
css = css.replace("var(--font-outfit)", "'Outfit'")

# ── 내부 링크를 해시 라우팅으로 바꾼다 ────────────────────────
known = {p["route"] for p in pages}


def rewrite(html: str) -> str:
    def sub(m):
        href = m.group(1)
        if href in known:
            return f'href="#{href}"'
        if href.startswith("/") and not href.startswith("//"):
            # 미리보기에 없는 페이지는 죽은 링크로 두지 않고 표시만 남긴다
            return f'href="#" data-missing="{href}"'
        return m.group(0)

    html = re.sub(r'href="(/[^"]*)"', sub, html)
    # 지도 iframe 은 아티팩트 CSP 가 막는다. 자리만 알려 준다
    html = re.sub(
        r"<iframe[^>]*></iframe>",
        '<div class="pv-noembed">지도는 미리보기에서 표시되지 않습니다 · '
        "실제 사이트에서는 정상 표시됩니다</div>",
        html,
    )
    return embed_images(html)


# ── public/ 이미지를 통째로 심는다 ───────────────────────────
# next/image 는 /_next/image?url=... 로 서빙하는데 아티팩트에는 그 경로가 없다.
# 원본을 data URI 로 바꿔야 사진이 뜬다.
PUBLIC = ROOT / "public"
_MIME = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
         ".svg": "image/svg+xml", ".avif": "image/avif", ".gif": "image/gif"}
_embedded: dict[str, str] = {}


def _data_uri(name: str) -> str | None:
    if name in _embedded:
        return _embedded[name]
    path = PUBLIC / name.lstrip("/")
    mime = _MIME.get(path.suffix.lower())
    if not path.is_file() or mime is None:
        return None
    uri = f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode()}"
    _embedded[name] = uri
    print(f"  이미지 {name}  {path.stat().st_size // 1024}KB")
    return uri


def embed_images(html: str) -> str:
    # srcset 은 여러 폭을 나열하는데 원본 한 장으로 충분하다. 통째로 지운다
    html = re.sub(r'\ssrcsets?="[^"]*"', "", html)

    def sub(m):
        raw = html_mod.unescape(m.group(1))
        # /_next/image?url=%2Fclinic-interior.jpg&w=... 에서 원본 경로를 되찾는다
        hit = re.search(r"[?&]url=([^&]+)", raw)
        name = unquote(hit.group(1)) if hit else raw
        uri = _data_uri(name)
        return f'src="{uri}"' if uri else m.group(0)

    return re.sub(r'src="(/[^"]*)"', sub, html)


sections = "".join(
    f'<div class="pv-page" data-route="{p["route"]}" hidden>{rewrite(p["body"])}</div>' for p in pages
)
options = "".join(
    f'<option value="{p["route"]}">{"초안 모아보기" if p["route"] == DRAFTS else p["route"]}</option>'
    for p in sorted(pages, key=lambda x: (x["route"] != DRAFTS, x["route"]))
)
home = DRAFTS if drafts else "/"
drafts_link = f'<a href="#{DRAFTS}">초안 모아보기</a>' if drafts else "<span>미리보기</span>"

SHELL = """
/* 껍데기는 폭을 잡지 않는다. 페이지가 제 반응형 규칙대로 화면을 다 쓴다 */
.pv-page{width:100%}
/* 미리보기는 정적 스냅샷이라 메뉴 부품이 붙지 않아 햄버거가 먹통이 된다.
   헤더에 이미 들어 있는 메뉴를 그대로 펼쳐 쓰는 것으로 대신한다 */
@media (max-width:1023px){
  .pv-menu-open .navmenu{
    display:block;position:absolute;left:0;right:0;top:100%;margin:0;
    max-height:82dvh;overflow-y:auto;background:var(--surface,#fff);
    border-bottom:1px solid var(--line,#e6e8e3);
    padding:1.25rem clamp(1.5rem,6vw,7rem) 7rem;
  }
  .pv-menu-open .navmenu .navitem{display:block;margin-bottom:1.5rem}
  .pv-menu-open .navmenu .navtrigger{padding-left:0;font-weight:700;color:var(--ink,#171a18)}
  .pv-menu-open .navmenu .navchev{display:none}
  .pv-menu-open .navmenu .navpanel{
    position:static;opacity:1;visibility:visible;transform:none;padding-top:.5rem}
  .pv-menu-open .navmenu .navcard{border:0;box-shadow:none;padding:0;background:none;
    min-width:0!important;width:auto!important}
}

.pv-toast{position:fixed;left:50%;bottom:5rem;transform:translateX(-50%);z-index:70;
  background:#171a18;color:#fbfbf9;border-radius:9999px;padding:.75rem 1.5rem;
  font-size:.9375rem;font-weight:500;box-shadow:0 12px 32px rgba(0,0,0,.22)}
.pv-noembed{display:flex;align-items:center;justify-content:center;min-height:14rem;
  border:1px dashed var(--line,#e6e8e3);border-radius:1rem;background:var(--surface-2,#f5f6f4);
  color:var(--faint,#8d958f);font-size:.8125rem;text-align:center;padding:1.5rem;line-height:1.7}
.pv-bar{position:fixed;right:1rem;bottom:1rem;z-index:2147483647;display:flex;gap:.5rem;
  align-items:center;padding:.5rem .625rem;border-radius:999px;background:#171a18;
  box-shadow:0 6px 24px rgba(0,0,0,.28)}
.pv-bar select{appearance:none;border:0;border-radius:999px;background:#2a2f2c;color:#fff;
  font:inherit;font-size:.75rem;padding:.375rem .75rem;width:11rem;cursor:pointer;
  text-overflow:ellipsis}
.pv-bar span{color:#8d958f;font-size:.6875rem;letter-spacing:.08em;text-transform:uppercase}
.pv-bar a{color:#fff;font-size:.8125rem;font-weight:600;padding:.375rem .5rem;white-space:nowrap}
.pv-drafts{max-width:52rem;margin:0 auto;padding:2.5rem 1.25rem 7rem;color:#171a18}
.pv-drafts h1{font-size:1.75rem;font-weight:800;line-height:1.3}
.pv-drafts>p{margin-top:.5rem;color:#5b635e}
.pv-drafts h2{margin:2.25rem 0 .75rem;font-size:1.0625rem;font-weight:700;color:#1e5b45}
.pv-drafts li{display:flex;gap:1rem;align-items:baseline;border-top:1px solid #e6e8e3;padding:1rem 0}
.pv-drafts li>a:last-child{min-width:0;flex:1}
.pv-drafts b,.pv-drafts span,.pv-drafts small{display:block}
.pv-drafts b{font-size:1.0625rem;line-height:1.45}
.pv-drafts span{margin-top:.25rem;color:#5b635e;font-size:.9375rem;line-height:1.6}
.pv-drafts small{margin-top:.375rem;color:#6b736e;font-size:.8125rem}
.pv-drafts .pv-pr{flex:none;width:2.75rem;font-weight:700;color:#95661f}
@media print{.pv-bar{display:none}}
"""

JS = r"""
(function(){
  var pages=[].slice.call(document.querySelectorAll('.pv-page'));
  var sel=document.getElementById('pv-route');
  function show(route){
    var hit=false;
    pages.forEach(function(el){
      var on=el.dataset.route===route;
      el.hidden=!on; if(on)hit=true;
    });
    if(!hit&&pages.length){pages[0].hidden=false;route=pages[0].dataset.route;}
    sel.value=route;
    window.scrollTo(0,0);
    replayIntro();
  }

  /* 첫 화면 애니메이션은 문서가 열릴 때 한 번만 돈다. 여기는 30개 페이지가
     한 파일에 쌓여 있어서, 보고 있지도 않은 사이에 다 끝나 버린다.
     페이지를 바꿀 때마다 그 페이지 것만 다시 건다 */
  function replayIntro(){
    var live=pages.filter(function(el){return !el.hidden;})[0];
    if(!live)return;
    var els=live.querySelectorAll('.enter,.answer-mark path');
    var i;
    // 크롤러가 끝난 상태를 인라인으로 굳혀 담는다(opacity:1 등). 그대로 두면
    // 애니메이션을 다시 걸어도 인라인 값이 이겨서 아무 일도 일어나지 않는다
    var FROZEN=['opacity','filter','transform'];
    for(i=0;i<els.length;i++){
      for(var k=0;k<FROZEN.length;k++)els[i].style.removeProperty(FROZEN[k]);
      els[i].style.animation='none';
    }
    // 끄기와 켜기 사이에 리플로우를 한 번만 강제한다. 하나씩 껐다 켜면
    // 서로 다른 프레임에 다시 시작해 순서가 흐트러진다
    if(els.length)els[0].getBoundingClientRect();  // SVG 에는 offsetWidth 가 없다
    for(i=0;i<els.length;i++)els[i].style.animation='';
  }
  function fromHash(){
    var h=decodeURIComponent(location.hash.replace(/^#/,''))||HOME;
    show(h.charAt(0)==='/'?h:HOME);
  }
  // 크롤러가 애니메이션을 최종 상태로 굳혀 담기 때문에, 움직임을 보여주려면
  // 미리보기에서 다시 걸어줘야 한다. 화면에 들어올 때 한 번씩 재생한다
  if (window.IntersectionObserver) {
    var io=new IntersectionObserver(function(es){
      es.forEach(function(e){
        if(!e.isIntersecting) return;
        var el=e.target;
        el.style.animation='none';
        // SVG 요소에는 offsetWidth 가 없다. 리플로우는 이걸로 강제한다
        el.getBoundingClientRect();
        el.style.animation='';
      });
    },{threshold:.35});
    document.querySelectorAll('.ring-arc,.ring-label,.ring-fill').forEach(function(el){io.observe(el);});
  }

  /* 용어사전 검색. 실제 사이트에서는 React 가 하는 일을 data-* 를 보고 흉내 낸다
     (src/components/glossary-browser.tsx 와 같은 규칙) */
  document.querySelectorAll('[data-glossary]').forEach(function(root){
    var input=root.querySelector('input[type=search]');
    var count=root.querySelector('[data-gl-count]');
    var total=count?count.getAttribute('data-gl-count'):'';
    var ch='';
    function apply(){
      var n=(input.value||'').toLowerCase().replace(/\s+/g,'');
      var jamo=/^[\u3131-\u314e]+$/.test(n);
      var shown=0;
      root.querySelectorAll('[data-gl-ch]').forEach(function(a){
        var ok=(!ch||a.getAttribute('data-gl-ch')===ch)&&(!n||(jamo?a.getAttribute('data-gl-initials'):a.getAttribute('data-gl-text')).indexOf(n)>=0);
        a.hidden=!ok; if(ok)shown++;
      });
      root.querySelectorAll('[data-gl-group]').forEach(function(g){
        g.hidden=!g.querySelector('[data-gl-ch]:not([hidden])');
      });
      root.querySelectorAll('[data-ch-btn]').forEach(function(b){
        var on=b.getAttribute('data-ch-btn')===ch;
        b.setAttribute('aria-pressed',on?'true':'false');
        b.className=b.className.replace(/border-herb bg-herb text-white|border-line bg-surface hover:border-herb/,on?'border-herb bg-herb text-white':'border-line bg-surface hover:border-herb');
      });
      if(count)count.textContent=String(shown)===total?total+'개 용어':shown+'개 찾음';
    }
    input&&input.addEventListener('input',apply);
    root.querySelectorAll('[data-ch-btn]').forEach(function(b){
      b.addEventListener('click',function(){var k=b.getAttribute('data-ch-btn');ch=(ch===k&&k)?'':k;apply();});
    });
  });

  /* 증상 자가 확인 (src/components/symptom-checker.tsx 와 같은 규칙) */
  document.querySelectorAll('[data-checker]').forEach(function(root){
    var order=JSON.parse(root.getAttribute('data-ck-order')||'{}');
    var picks=[];
    function show(to){ root.querySelectorAll('[data-ck-panel]').forEach(function(p){ p.hidden=p.getAttribute('data-ck-panel')!==to; }); }
    root.querySelectorAll('[data-ck-go]').forEach(function(b){
      b.addEventListener('click',function(){ var to=b.getAttribute('data-ck-go'); if(/-q0$/.test(to)) picks=[]; show(to); });
    });
    root.querySelectorAll('[data-ck-pick]').forEach(function(b){
      b.addEventListener('click',function(){
        var qi=+b.getAttribute('data-ck-q'); picks=picks.slice(0,qi); picks.push(JSON.parse(b.getAttribute('data-ck-scores')));
        var next=b.getAttribute('data-ck-next'); if(next){ show(next); return; }
        var area=b.getAttribute('data-ck-area'), tot={};
        picks.forEach(function(p){ for(var k in p) tot[k]=(tot[k]||0)+p[k]; });
        var ranked=(order[area]||[]).map(function(c,i){return {k:c[0],n:c[1],s:tot[c[0]]||0,i:i};})
          .filter(function(x){return x.s>0;}).sort(function(a,b){return b.s-a.s||a.i-b.i;});
        var id=ranked[0]?area+'-r-'+ranked[0].k:area+'-r-none'; show(id);
        var panel=root.querySelector('[data-ck-panel="'+id+'"]'), al=panel&&panel.querySelector('[data-ck-also]');
        if(al){ al.hidden=!ranked[1]; if(ranked[1]) al.textContent='함께 살펴볼 손상 · '+ranked[1].n; }
      });
    });
  });

  /* 원장 칼럼 원장별 보기 (src/components/column-filter.tsx 와 같은 규칙) */
  document.querySelectorAll('[data-column-filter]').forEach(function(root){
    var btns=root.querySelectorAll('[data-author-btn]');
    btns.forEach(function(b){
      b.addEventListener('click',function(){
        var who=b.getAttribute('data-author-btn');
        root.querySelectorAll('[data-author]').forEach(function(c){
          c.hidden=!!who&&c.getAttribute('data-author')!==who;
        });
        btns.forEach(function(x){
          var on=x===b;
          x.setAttribute('aria-pressed',on?'true':'false');
          x.className=x.className.replace(/bg-herb text-white shadow-sm|text-muted hover:text-ink/,on?'bg-herb text-white shadow-sm':'text-muted hover:text-ink');
        });
      });
    });
  });

  sel.addEventListener('change',function(){location.hash=sel.value;});
  window.addEventListener('hashchange',fromHash);
  document.addEventListener('click',function(e){
    if(!e.target.closest)return;
    var mb=e.target.closest('button[aria-controls="mobile-nav"]');
    if(mb){
      e.preventDefault();
      var hd=mb.closest('header');
      if(hd)hd.classList.toggle('pv-menu-open');
      return;
    }
    var a=e.target.closest('a[data-missing]');
    if(a){e.preventDefault();return;}
    /* 미리보기는 정적 스냅샷이라 PhoneLink 가 붙지 않는다.
       tel: 을 그대로 두면 샌드박스가 오류 화면을 띄우므로 여기서 막고
       실제 사이트에서 PC 가 하는 일(복사)을 흉내 낸다 */
    var t=e.target.closest('a[href^="tel:"]');
    if(t){
      e.preventDefault();
      var num=t.getAttribute('href').slice(4);
      if(navigator.clipboard)navigator.clipboard.writeText(num).catch(function(){});
      var el=document.createElement('div');
      el.className='pv-toast';
      el.textContent='전화번호를 복사했습니다 · '+num;
      document.body.appendChild(el);
      setTimeout(function(){el.remove();},2600);
    }
  });
  fromHash();
})();
"""

html = f"""<meta charset="utf-8">
<title>김포한강한의원 미리보기</title>
<meta name="claude:search" content="김포한강한의원 홈페이지 전체를 배포 전에 살펴보는 미리보기. 검수를 기다리는 원장 칼럼 초안을 주별로 모아 보고, 우측 하단 메뉴로 각 페이지를 옮겨 다니는 정지 화면이다.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Outfit:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">
<style>{"".join(faces)}</style>
<style>{css}</style>
<style>{SHELL}</style>
{sections}
<div class="pv-bar">{drafts_link}<select id="pv-route" aria-label="페이지 선택">{options}</select></div>
<script>var HOME="{home}";{JS}</script>
"""

out = CACHE / "preview.html"
out.write_text(html)
print(f"\n{out}  {out.stat().st_size / 1024 / 1024:.2f}MB")
