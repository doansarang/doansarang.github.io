#!/usr/bin/env python3
"""도안사랑교회 홈페이지 빌드 스크립트.

_build/content.json(글, 영상, 앨범)과 _build/pages/*.html(교회소개 본문)을 읽어
사이트 HTML을 만든다. 사진은 assets/img 아래에 있다.

    python3 _build/build.py
"""
import datetime
import glob
import hashlib
import html
import json
import os
import re

import yaml

try:  # 사진 줄이기(없으면 원본을 그대로 쓴다)
    from PIL import Image, ImageOps
except ImportError:
    Image = None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = json.load(open(os.path.join(ROOT, "_build", "content.json"), encoding="utf-8"))
SITE = DATA["site_url"].rstrip("/")


# ---------------------------------------------------------------- 글 파일 읽기 (_content/)
# 사랑이야기, 앨범, 행사는 글마다 한 파일이다. Pages CMS 관리 화면에서 고치면 이 파일들이 바뀐다.

def _read(path):
    raw = open(path, encoding="utf-8").read().replace("\r\n", "\n")
    if path.endswith(".md"):
        m = re.match(r"^---\n(.*?)\n---\n?(.*)$", raw, re.S)
        fm, body = (m.group(1), m.group(2)) if m else ("", raw)
    else:
        fm, body = raw, ""
    data = yaml.safe_load(fm) or {}
    data["body"] = data.get("body") or body
    return data


def _iso(v):
    return v.isoformat()[:10] if hasattr(v, "isoformat") else str(v or "")[:10]


def _lines(body):
    return [ln.strip() for ln in str(body or "").splitlines() if ln.strip()]


def _yt_id(s):
    s = str(s or "").strip()
    m = re.search(r"(?:v=|youtu\.be/|embed/|shorts/|live/)([A-Za-z0-9_-]{11})", s)
    return m.group(1) if m else (s if re.fullmatch(r"[A-Za-z0-9_-]{11}", s) else None)


def _imgs(v):
    if not v:
        return []
    v = v if isinstance(v, list) else [v]
    return [x if str(x).startswith("/") else "/" + str(x) for x in v if x]


def _entries(kind, pattern):
    for path in glob.glob(os.path.join(ROOT, "_content", kind, pattern)):
        yield os.path.splitext(os.path.basename(path))[0], _read(path)


def load_posts():
    posts = []
    for pid, d in _entries("album", "*.md"):
        date = _iso(d.get("date"))
        posts.append({"id": pid, "title": d.get("title") or "제목 없음", "date": date.replace("-", "."),
                      "text": _lines(d.get("body")), "images": _imgs(d.get("images")),
                      "youtube": [y for y in map(_yt_id, d.get("youtube") or []) if y],
                      "_sort": (_iso(d.get("sort_date")) or date, pid)})
    return sorted(posts, key=lambda p: p["_sort"], reverse=True)


def load_story():
    out = []
    for sid, d in _entries("story", "*.md"):
        date = _iso(d.get("date"))
        out.append({"id": sid, "title": d.get("title") or "제목 없음", "date": date.replace("-", "."),
                     "text": _lines(d.get("body")), "images": _imgs(d.get("images")),
                     "og_image": (_imgs(d.get("share_image")) or [None])[0], "_sort": (date, sid)})
    return sorted(out, key=lambda x: x["_sort"], reverse=True)


def load_events():
    out = []
    for eid, d in _entries("events", "*.yml"):
        poster = (_imgs(d.get("poster")) or [None])[0]
        if not poster or not d.get("date"):
            continue
        out.append({"id": eid, "label": d.get("label") or "행사", "title": d.get("title") or "",
                    "lead": d.get("lead") or "", "date": _iso(d.get("date")), "when": d.get("when") or "",
                    "place": d.get("place") or "", "poster": poster, "link": d.get("link") or "",
                    "snow": bool(d.get("snow")),
                    # 영어 페이지용 (title_en이 있어야 영어 대문에 나온다)
                    "en": {k: d.get(k + "_en") or "" for k in ("label", "title", "lead", "when", "place")},
                    "people": [(x.get("role", ""), x.get("name", "")) for x in (d.get("people") or []) if x]})
    return sorted(out, key=lambda e: e["date"])


# ---------------------------------------------------------------- 사진 자동 줄이기
# 관리 화면으로 올린 사진(/assets/img/uploads/)은 휴대폰 원본이라 크다.
# 화면용으로 줄인 사본을 /assets/img/auto/ 에 만들어 쓴다(원본은 그대로 둔다).

SIZES = {"large": (1600, False), "thumb": (700, True), "poster": (720, False)}


def resized(src, kind):
    # 관리 화면 사진은 uploads/에 들어가지만, 사진 폴더 설정을 넓힌 뒤 assets/img/ 바로 아래로 올라간 사진도 줄인다.
    if not Image or os.path.dirname(src) not in ("/assets/img/uploads", "/assets/img"):
        return src
    path = os.path.join(ROOT, src.lstrip("/"))
    if not os.path.exists(path):
        return src
    name = os.path.splitext(os.path.basename(src))[0] + ".jpg"
    rel = f"/assets/img/auto/{kind}/{name}"
    out = os.path.join(ROOT, rel.lstrip("/"))
    if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(path):
        os.makedirs(os.path.dirname(out), exist_ok=True)
        im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
        size, square = SIZES[kind]
        if square:
            im = ImageOps.fit(im, (size, size), Image.LANCZOS)
        else:
            im.thumbnail((size, size * 2), Image.LANCZOS)
        im.save(out, "JPEG", quality=84, optimize=True, progressive=True)
    return rel


def image_size(src):
    try:
        with Image.open(os.path.join(ROOT, src.lstrip("/"))) as im:
            return ImageOps.exif_transpose(im).size
    except Exception:
        return (0, 0)


DATA["posts"] = load_posts()
DATA["story"] = load_story()
DATA["events"] = load_events()


def load_hero():
    path = os.path.join(ROOT, "_content", "hero.yml")
    if not os.path.exists(path):
        return []
    d = yaml.safe_load(open(path, encoding="utf-8")) or {}
    # position: 사진에서 꼭 보여야 할 쪽. 좌우(left/center/right)와 위아래(top/bottom)를 함께 적을 수 있다. 예) center top
    xs = {"left": "0%", "center": "50%", "right": "100%", "왼쪽": "0%", "가운데": "50%", "오른쪽": "100%"}
    ys = {"top": "25%", "middle": "50%", "bottom": "75%", "위": "25%", "아래": "75%"}
    out = []
    for s in d.get("slides") or []:
        img = (_imgs(s.get("image")) or [None])[0]
        if img:
            x, y = "50%", "50%"
            for w in str(s.get("position") or "center").split():
                x = xs.get(w, x)
                y = ys.get(w, y)
            # phone: 휴대폰(세로 화면)에서 가운데로 올 지점. left/center/right 또는 0~100% 숫자. 비우면 position과 같다
            ph = str(s.get("phone") or "").strip()
            mx = ph if ph.endswith("%") else xs.get(ph, x)
            out.append({"image": resized(img, "large"), "alt": s.get("alt") or "", "alt_en": s.get("alt_en") or "",
                        "x": f"{x} {y}", "mx": mx})
    return out


DATA["hero"] = load_hero()


def _ver(rel):
    # 파일 내용이 바뀌면 주소 뒤 ?v= 값도 바뀌어서, 방문자 브라우저가 예전 파일을 재사용하지 않는다.
    with open(os.path.join(ROOT, rel), "rb") as fh:
        return hashlib.md5(fh.read()).hexdigest()[:8]


CSS_V = _ver("assets/css/style.css")
JS_V = _ver("assets/js/main.js")
SERMON_URL = DATA["links"]["sermons"]
JANNA_URL = DATA["links"]["janna"]
F = DATA["footer"]
MAP_Q = "%EB%8C%80%EC%A0%84%EA%B4%91%EC%97%AD%EC%8B%9C%20%EC%9C%A0%EC%84%B1%EA%B5%AC%20%EC%9B%90%EC%8B%A0%ED%9D%A5%EB%82%A8%EB%A1%9C27%EB%B2%88%EA%B8%B8%2050"
NAVER_MAP = f"https://map.naver.com/p/search/{MAP_Q}"
KAKAO_MAP = f"https://map.kakao.com/?q={MAP_Q}"

MENU = [
    ("교회소개", "/welcome/", [("인사말", "/welcome/"), ("비전", "/vision/"),
                              ("예배시간", "/churchtime/"), ("오시는 길", "/directions/")]),
    ("사랑의말씀", SERMON_URL, [("설교모음", SERMON_URL), ("J안나방송", JANNA_URL)]),
    ("사랑의선교", "/missionization/", [("사랑의 선교지", "/missionization/"), ("선교&전도 앨범", "/album/")]),
    ("사랑이야기", "/story/", []),
]
SECTION_OF = {
    "/welcome/": 0, "/vision/": 0, "/churchtime/": 0, "/directions/": 0,
    "/missionization/": 2, "/album/": 2, "/story/": 3,
}
# 교회소개 하위 메뉴 (각 소개 페이지 위쪽 탭)
SUBNAV = {0: MENU[0][2], 2: MENU[2][2]}

WORSHIP = [
    ("주일 오전예배", "10:50", ""),
    ("주일 오후예배", "13:50", ""),
    ("수요예배", "19:30", ""),
    ("금요예배", "20:00", ""),
    ("새벽예배", "05:00", "토요일 제외"),
]

# ---------------------------------------------------------------- 영어 페이지 (/en/)
# 소개 페이지만 영어로 만든다. 앨범과 사랑이야기 글은 한국어 원문으로 연결한다.
MENU_EN = [
    ("About", "/en/welcome/", [("Welcome", "/en/welcome/"), ("Vision", "/en/vision/"),
                              ("Worship Times", "/en/churchtime/"), ("Directions", "/en/directions/")]),
    ("Sermons", SERMON_URL, [("Sermon Videos (Korean)", SERMON_URL), ("J Anna Broadcast (Korean)", JANNA_URL)]),
    ("Missions", "/en/missionization/", [("Mission Fields", "/en/missionization/"), ("Mission Album (Korean)", "/album/")]),
]
SECTION_OF_EN = {"/en/welcome/": 0, "/en/vision/": 0, "/en/churchtime/": 0, "/en/directions/": 0, "/en/missionization/": 2}
SUBNAV_EN = {0: MENU_EN[0][2], 2: MENU_EN[2][2]}
PAGES_EN = [
    {"path": "/en/welcome/", "src": "welcome", "title": "Welcome", "heading": "Welcome",
     "desc": "A welcome from Rev. Jongok Anna Kim, Senior Pastor of Doan Sarang Church in Daejeon, Korea."},
    {"path": "/en/vision/", "src": "vision", "title": "Our Vision", "heading": "Our Vision",
     "desc": "A church that loves God, loves its neighbors, and grows through the Word."},
    {"path": "/en/churchtime/", "src": "churchtime", "title": "Worship Times", "heading": "Worship Times",
     "desc": "Sunday 10:50 AM and 1:50 PM, Wednesday 7:30 PM, Friday 8:00 PM, early morning prayer 5:00 AM (except Saturdays)."},
    {"path": "/en/directions/", "src": "directions", "title": "Directions", "heading": "Directions",
     "desc": "50, Wonsinheungnam-ro 27beon-gil, Yuseong-gu, Daejeon, Korea. Phone +82-42-471-9904."},
    {"path": "/en/missionization/", "src": "missionization", "title": "Mission Fields", "heading": "Mission Fields",
     "tagline": "You are witnesses of these things.<br>Luke 24:48",
     "desc": "Military, overseas and campus missions of Doan Sarang Church."},
]
# 한국어 페이지와 짝이 되는 영어 페이지 (언어 바꾸기 버튼과 검색엔진 안내에 쓴다)
KO_EN = {"/": "/en/", "/welcome/": "/en/welcome/", "/vision/": "/en/vision/", "/churchtime/": "/en/churchtime/",
         "/directions/": "/en/directions/", "/missionization/": "/en/missionization/"}
EN_KO = {v: k for k, v in KO_EN.items()}
WORSHIP_EN = [
    ("Sunday Morning", "10:50 AM", ""),
    ("Sunday Afternoon", "1:50 PM", ""),
    ("Wednesday", "7:30 PM", ""),
    ("Friday", "8:00 PM", ""),
    ("Early Morning Prayer", "5:00 AM", "Except Saturdays"),
]
ADDRESS_EN = "50, Wonsinheungnam-ro 27beon-gil, Yuseong-gu, Daejeon, Republic of Korea"
TEL_EN, TEL_EN_LINK = "+82-42-471-9904", "+82-42-471-9904"
GOOGLE_MAP = f"https://www.google.com/maps/search/?api=1&query={MAP_Q}"
VIDEO_EN = {"xmflJ1om7DU": "Introducing Doan Sarang Church", "cksPQdiHNP8": "Meet Rev. Jongok Anna Kim"}


def esc(s):
    return html.escape(s, quote=True)


def ext(url):
    return ' target="_blank" rel="noopener"' if url.startswith("http") else ""


# ---------------------------------------------------------------- 공통 틀

def header(active, lang="ko", alt=None):
    en = lang == "en"
    menu = MENU_EN if en else MENU
    items = []
    for i, (name, url, subs) in enumerate(menu):
        cls = ["has-sub"] if subs else []
        if active == i:
            cls.append("active")
        sub_html = ""
        if subs:
            sub_html = '<ul class="dropdown">' + "".join(
                f'<li><a href="{esc(u)}"{ext(u)}>{esc(n)}</a></li>' for n, u in subs) + "</ul>"
        cur = ' aria-current="true"' if active == i else ""
        items.append(f'<li class="{" ".join(cls)}"><a class="top" href="{esc(url)}"{ext(url)}{cur}>{esc(name)}</a>{sub_html}</li>')

    mitems = []
    for i, (name, url, subs) in enumerate(menu):
        sub_html = btn = ""
        if subs:
            btn = f'<button class="m-toggle" type="button" aria-label="{"Show submenu" if en else "하위 메뉴 펼치기"}"></button>'
            sub_html = "<ul>" + "".join(f'<li><a href="{esc(u)}"{ext(u)}>{esc(n)}</a></li>' for n, u in subs) + "</ul>"
        mitems.append(f'<li class="{"open" if active == i else ""}"><a class="m-top" href="{esc(url)}"{ext(url)}>{esc(name)}</a>{btn}{sub_html}</li>')

    # 언어 바꾸기: 짝이 되는 페이지가 있으면 그 페이지로, 없으면 상대 언어의 대문으로
    if en:
        sw = f'<a class="lang-switch" href="{esc(alt or "/")}" lang="ko" hreflang="ko">한국어</a>'
    else:
        sw = f'<a class="lang-switch" href="{esc(alt or "/en/")}" lang="en" hreflang="en" aria-label="English">EN</a>'
    t = (dict(home="/en/", logo_alt="Doan Sarang Church", nav="Main menu", open="Open menu", mnav="Mobile menu",
              name="Doan Sarang Church", close="Close menu", office="Office", tel=TEL_EN, tel_link=TEL_EN_LINK) if en else
         dict(home="/", logo_alt="대한예수교장로회 도안사랑교회", nav="주 메뉴", open="메뉴 열기", mnav="모바일 메뉴",
              name="도안사랑교회", close="메뉴 닫기", office="사무실", tel=F["tel"], tel_link=F["tel_link"]))
    return f"""<header class="site-header">
  <div class="wrap header-inner">
    <a class="logo" href="{t['home']}"><img src="/assets/img/site/logo.png" alt="{t['logo_alt']}" width="166" height="42"></a>
    <nav class="main-menu" aria-label="{t['nav']}"><ul>{''.join(items)}</ul></nav>
    {sw}
    <button class="m-menu-btn" type="button" aria-label="{t['open']}" aria-expanded="false"><span></span><span></span><span></span></button>
  </div>
</header>
<div class="m-dim"></div>
<nav class="m-menu" aria-label="{t['mnav']}">
  <div class="m-menu-head"><span>{t['name']}</span><button class="m-close" type="button" aria-label="{t['close']}">&times;</button></div>
  <ul>{''.join(mitems)}</ul>
  <p class="m-menu-foot">{t['office']} <a href="tel:{esc(t['tel_link'])}">{esc(t['tel'])}</a></p>
</nav>"""


def footer(lang="ko"):
    if lang == "en":
        links = "".join(f'<li><a href="{esc(u)}"{ext(u)}>{esc(n)}</a></li>' for n, u, _ in MENU_EN)
        return f"""<footer class="site-footer">
  <div class="wrap footer-inner">
    <div class="footer-church">
      <p class="footer-name">Doan Sarang Church</p>
      <p>Presbyterian Church in Korea</p>
    </div>
    <dl class="footer-info">
      <div><dt>Address</dt><dd>{esc(ADDRESS_EN)}</dd></div>
      <div><dt>Office</dt><dd><a href="tel:{esc(TEL_EN_LINK)}">{esc(TEL_EN)}</a></dd></div>
    </dl>
    <nav class="footer-menu" aria-label="Footer menu"><ul>{links}</ul></nav>
  </div>
  <div class="wrap copyright">Copyright&copy; {esc(F['year'])} Doan Sarang Church. All rights reserved.</div>
</footer>"""
    links = "".join(f'<li><a href="{esc(u)}"{ext(u)}>{esc(n)}</a></li>' for n, u, _ in MENU)
    return f"""<footer class="site-footer">
  <div class="wrap footer-inner">
    <div class="footer-church">
      <p class="footer-name">도안사랑교회</p>
      <p>대한예수교장로회</p>
    </div>
    <dl class="footer-info">
      <div><dt>주소</dt><dd>{esc(F['address'])}</dd></div>
      <div><dt>사무실</dt><dd><a href="tel:{esc(F['tel_link'])}">{esc(F['tel'])}</a></dd></div>
    </dl>
    <nav class="footer-menu" aria-label="하단 메뉴"><ul>{links}</ul></nav>
  </div>
  <div class="wrap copyright">Copyright&copy; {esc(F['year'])} 도안사랑교회. All rights reserved.</div>
</footer>"""


ANALYTICS = """<script src="https://wcs.naver.net/wcslog.js"></script>
<script>if(!wcs_add) var wcs_add = {};wcs_add["wa"] = "%s";if(window.wcs){wcs_do();}</script>""" % DATA["naver_wa"]


def old_url_script():
    """예전 라이믹스 주소(?mid=..., ?document_srl=..., /게시판/글번호)를 새 페이지로 넘겨준다."""
    pages = [p["path"].strip("/") for p in DATA["image_pages"]] + ["album", "story"]
    posts = [str(p["id"]) for p in DATA["posts"]]
    return ("<script>(function(){var q=new URLSearchParams(location.search),"
            f"P={json.dumps(pages)},A={json.dumps(posts)},"
            "d=q.get('document_srl')||(location.pathname.match(/\\/(\\d+)\\/?$/)||[])[1],m=q.get('mid'),t=null;"
            "if(d&&A.indexOf(d)>=0)t='/album/'+d+'/';else if(m)t=P.indexOf(m)>=0?'/'+m+'/':'/';"
            "else if(/\\.php$/.test(location.pathname))t='/';"
            "if(t&&t!==location.pathname+location.search)location.replace(t);})();</script>")


def page(path, title, body, active=None, body_class="", description=None, og=None):
    en = path.startswith("/en/")
    lang = "en" if en else "ko"
    alt = EN_KO.get(path) if en else KO_EN.get(path)
    og_src, og_w, og_h, og_alt = og or ("/assets/img/site/og-logo.jpg", 1200, 630,
                                        "Doan Sarang Church logo" if en else "도안사랑교회 로고")
    if en:
        full_title = f"{title} | Doan Sarang Church" if title else "Doan Sarang Church | Loving God, Loving Our Neighbors"
        desc = description or "Doan Sarang Church in Daejeon, Korea. A church that loves God and loves its neighbors."
    else:
        full_title = f"{title} | 도안사랑교회" if title else "도안사랑교회 | 하나님을 사랑하고 이웃을 사랑하는 교회"
        desc = description or DATA["description"]
    alternates = ""
    if alt:
        ko_url, en_url = (alt, path) if en else (path, alt)
        alternates = (f'<link rel="alternate" hreflang="ko" href="{SITE}{ko_url}">\n'
                      f'<link rel="alternate" hreflang="en" href="{SITE}{en_url}">\n'
                      f'<link rel="alternate" hreflang="x-default" href="{SITE}{ko_url}">\n')
    url_path = "/404.html" if path == "/404/" else path
    doc = f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="theme-color" content="#9e0b22">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{"Doan Sarang Church" if en else "도안사랑교회"}">
<meta property="og:title" content="{esc(full_title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:image" content="{SITE}{og_src}">
{f"""<meta property="og:image:width" content="{og_w}">
<meta property="og:image:height" content="{og_h}">
""" if og_w else ""}<meta property="og:image:alt" content="{esc(og_alt)}">
<meta name="twitter:card" content="summary_large_image">
<meta property="og:url" content="{SITE}{url_path}">
<link rel="canonical" href="{SITE}{url_path}">
{alternates}<link rel="icon" href="/assets/img/site/favicon.png">
<link rel="apple-touch-icon" href="/assets/img/site/apple-touch-icon.png">
<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/pretendard@1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@fontsource/gowun-batang@5.3.0/400.css">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@fontsource/gowun-batang@5.3.0/700.css">
<link rel="stylesheet" href="/assets/css/style.css?v={CSS_V}">
{old_url_script() if path in ("/", "/404/") else ""}
</head>
<body class="{body_class}">
<a class="skip" href="#content">{"Skip to content" if en else "본문 바로가기"}</a>
{header(active, lang, alt)}
<main id="content">
{body}
</main>
{footer(lang)}
<script src="/assets/js/main.js?v={JS_V}"></script>
{ANALYTICS}
</body>
</html>
"""
    out = os.path.join(ROOT, "404.html") if path == "/404/" else (
        os.path.join(ROOT, path.strip("/"), "index.html") if path != "/" else os.path.join(ROOT, "index.html"))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(doc)


def yt(vid, title):
    return (f'<div class="video"><iframe src="https://www.youtube.com/embed/{esc(vid)}" title="{esc(title)}" '
            'allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" '
            'allowfullscreen loading="lazy"></iframe></div>')


def page_head(title, active, path, lead=""):
    """소개 페이지들 위쪽의 붉은 제목 띠와 하위 탭."""
    en = path.startswith("/en/")
    menu, subnav = (MENU_EN, SUBNAV_EN) if en else (MENU, SUBNAV)
    tabs = ""
    if active in subnav:
        tabs = f'<nav class="subnav" aria-label="{"Section menu" if en else "하위 메뉴"}"><ul>' + "".join(
            f'<li><a href="{esc(u)}"{" aria-current=\"page\"" if u == path else ""}>{esc(n)}</a></li>'
            for n, u in subnav[active]) + "</ul></nav>"
    lead_html = f'<p class="page-lead">{lead}</p>' if lead else ""
    return f"""<section class="page-band">
  <div class="wrap">
    <p class="page-section">{esc(menu[active][0]) if active is not None else ''}</p>
    <h1 class="page-title">{esc(title)}</h1>
    {lead_html}
  </div>
  <img class="band-mark" src="/assets/img/sub/mark-white.svg" alt="" aria-hidden="true">
</section>
{tabs}"""


def thumb_of(post):
    if os.path.exists(os.path.join(ROOT, "assets", "img", "thumbs", f'{post["id"]}.jpg')):
        return f'/assets/img/thumbs/{post["id"]}.jpg'
    if post["images"]:
        return resized(post["images"][0], "thumb")
    if post["youtube"]:
        return f'https://img.youtube.com/vi/{post["youtube"][0]}/hqdefault.jpg'
    return "/assets/img/site/og-logo.jpg"


def card(p):
    return f"""<li class="card">
  <a href="/album/{p['id']}/">
    <span class="thumb"><img src="{esc(thumb_of(p))}" alt="" loading="lazy" width="350" height="350"></span>
    <span class="card-title">{esc(p['title'])}</span>
  </a>
</li>"""


# ---------------------------------------------------------------- 대문

def event_block(lang="ko"):
    """content.json의 events 중 아직 지나지 않은 행사를 대문에 보여 준다.
    빌드한 날짜에 이미 지난 행사는 아예 빼고, 올려 둔 뒤 날짜가 지나면 브라우저에서 숨긴다."""
    today = datetime.date.today().isoformat()
    out = []
    en = lang == "en"
    for ev in DATA.get("events", []):
        if ev["date"] < today:
            continue
        if en:
            if not ev["en"]["title"]:
                continue
            ev = dict(ev, label=ev["en"]["label"] or "Event", title=ev["en"]["title"], lead=ev["en"]["lead"],
                      when=ev["en"]["when"], place=ev["en"]["place"], people=[], link="")
        rows = "".join(f'<div><dt>{esc(k)}</dt><dd>{esc(v)}</dd></div>' for k, v in
                       [("When" if en else "일시", ev["when"]), ("Where" if en else "장소", ev["place"])] + list(ev["people"]) if v)
        small = ev["poster"].replace(".jpg", "-720.jpg") if os.path.exists(
            os.path.join(ROOT, ev["poster"].replace(".jpg", "-720.jpg").lstrip("/"))) else resized(ev["poster"], "poster")
        w, h = image_size(small) if Image else (0, 0)
        dims = f' width="{w}" height="{h}"' if w else ""
        more = f'<a class="btn btn-line" href="{esc(ev["link"])}">안내 글 보기</a>' if ev.get("link") else ""
        lead = f'<p class="event-lead">{esc(ev["lead"])}</p>' if ev["lead"] else ""
        out.append(f"""<section class="event" data-date="{esc(ev['date'])}" aria-labelledby="event-{esc(ev['id'])}">
  <div class="wrap event-inner">
    <a class="event-poster js-zoom" href="{esc(resized(ev['poster'], 'large'))}"><img src="{esc(small)}" alt="{esc(ev['label'])} 「{esc(ev['title'])}」 {"poster" if en else "포스터"}"{dims}>{'<canvas class="snow" aria-hidden="true"></canvas>' if ev.get("snow") else ""}</a>
    <div class="event-text">
      <p class="event-tags"><span class="event-label">{esc(ev['label'])}</span><span class="event-dday" hidden></span></p>
      <h2 class="event-title" id="event-{esc(ev['id'])}">{esc(ev['title'])}</h2>
      {lead}
      <dl class="event-info">{rows}</dl>
      <p class="btn-row"><a class="btn btn-red js-zoom" href="{esc(resized(ev['poster'], 'large'))}">{"View poster" if en else "포스터 크게 보기"}</a>{more}</p>
    </div>
  </div>
</section>
""")
    return "".join(out)


def build_home():
    times = "".join(
        f'<li><span class="w-name">{esc(n)}</span><span class="w-time">{esc(t)}</span>'
        f'{f"<span class=w-note>{esc(note)}</span>" if note else ""}</li>'
        for n, t, note in WORSHIP)
    videos = "".join(f'<figure class="v-item">{yt(v["id"], v["title"])}<figcaption>{esc(v["title"])}</figcaption></figure>'
                     for v in DATA["home_videos"])
    latest = "".join(card(p) for p in DATA["posts"][:4])

    slides = DATA["hero"]
    photo = "".join(
        f'<div class="hero-slide is-photo" aria-hidden="true"><img src="{esc(s["image"])}" alt="" '
        f'style="object-position:{s["x"]};--mx:{s["mx"]}" loading="{"eager" if k == 0 else "lazy"}"></div>'
        for k, s in enumerate(slides))
    dots = ""
    if slides:
        labels = ["교회 소개 화면"] + [s["alt"] or f"사진 {k + 1}" for k, s in enumerate(slides)]
        dots = ('<div class="wrap hero-dots-wrap"><div class="hero-dots" role="group" aria-label="첫 화면 넘기기">'
                + "".join(f'<button type="button" class="hero-dot" aria-label="{esc(l)}"><span></span></button>' for l in labels)
                + '</div><p class="hero-photo-actions"><a class="btn btn-light" href="#worship">예배시간 보기</a>'
                + '<a class="btn btn-ghost" href="#visit">오시는 길</a></p>'
                + '<img class="hero-logo" src="/assets/img/sub/mark-white.svg" alt="" aria-hidden="true" width="848" height="800"></div>')
    body = f"""<section class="hero{' has-slides' if slides else ''}">
  <div class="hero-slides"><div class="hero-slide is-plain is-active"></div>{photo}</div>
  <div class="wrap hero-inner">
    <p class="hero-church">대한예수교장로회 도안사랑교회</p>
    <h1 class="hero-title"><span>온 맘 다해 하나님을 사랑하고</span> <span>이웃을 사랑하는 교회</span></h1>
    <p class="hero-verse">“네 마음을 다하고 목숨을 다하고 뜻을 다하고 힘을 다하여 주 너의 하나님을 사랑하라, 네 이웃을 네 자신과 같이 사랑하라” <cite>마가복음 12:30~31</cite></p>
    <p class="hero-actions"><a class="btn btn-light" href="#worship">예배시간 보기</a><a class="btn btn-ghost" href="#visit">오시는 길</a></p>
  </div>
  <img class="hero-mark" src="/assets/img/sub/mark-white.svg" alt="" aria-hidden="true">
  {dots}
</section>

{event_block()}<section class="worship" id="worship" aria-labelledby="worship-title">
  <div class="wrap">
    <div class="sec-head">
      <h2 class="sec-h" id="worship-title">예배 안내</h2>
      <p class="sec-sub">처음 오신 분도 누구나 함께 예배드릴 수 있습니다.</p>
    </div>
    <ul class="w-list">{times}</ul>
  </div>
</section>

<section class="welcome" aria-labelledby="welcome-title">
  <div class="wrap welcome-inner">
    <figure class="welcome-photo"><img src="/assets/img/sub/pastor.jpg" alt="말씀을 전하는 김종옥 담임목사" width="256" height="326" loading="lazy"></figure>
    <div class="welcome-text">
      <h2 class="sec-h" id="welcome-title">도안사랑교회를 방문하신 여러분, 진심으로 환영하고 사랑합니다.</h2>
      <p>도안사랑교회는 마음을 다해 하나님을 사랑하고 이웃을 사랑하는 교회로 부름을 받고 세워졌습니다. 하나님을 사랑해서 예배하고, 하나님의 사랑 안에서 섬기며, 이웃을 품고 기다리는 공동체가 되기를 소원합니다.</p>
      <p class="welcome-sign"><span>담임목사</span><img src="/assets/img/sub/signature.png" alt="김종옥" width="114" height="56"></p>
      <a class="text-link" href="/welcome/">인사말 전체 읽기</a>
    </div>
  </div>
</section>

<section class="word" aria-labelledby="word-title">
  <div class="wrap">
    <div class="sec-head sec-head-row">
      <h2 class="sec-h" id="word-title">말씀과 영상</h2>
      <p class="sec-links"><a class="text-link" href="{esc(SERMON_URL)}" target="_blank" rel="noopener">설교 영상 모두 보기</a><a class="text-link" href="{esc(JANNA_URL)}" target="_blank" rel="noopener">J안나방송</a></p>
    </div>
    <div class="v-grid">{videos}</div>
  </div>
</section>

<section class="mission" aria-labelledby="mission-title">
  <div class="wrap mission-inner">
    <figure class="mission-photo"><img src="/assets/img/sub/mission-home.jpg" alt="케냐 선교지에서 모인 주민들과 함께하는 선교팀" width="960" height="720" loading="lazy"></figure>
    <div class="mission-text">
      <h2 class="sec-h" id="mission-title">땅 끝까지 사랑을 전합니다</h2>
      <p class="mission-verse">“너희는 이 모든 일의 증인이라” <cite>누가복음 24:48</cite></p>
      <dl class="m-groups">
        <div><dt>군선교</dt><dd>사랑하는 사람들(Loving People)</dd></div>
        <div><dt>해외선교</dt><dd>케냐, 르완다, 서아프리카</dd></div>
        <div><dt>캠퍼스선교</dt><dd>카이스트, 디지스트, 충남대, 목원대</dd></div>
      </dl>
      <a class="text-link" href="/missionization/">선교지 자세히 보기</a>
    </div>
  </div>
</section>

<section class="latest" aria-labelledby="latest-title">
  <div class="wrap">
    <div class="sec-head sec-head-row">
      <h2 class="sec-h" id="latest-title">선교와 전도 앨범</h2>
      <p class="sec-links"><a class="text-link" href="/album/">앨범 전체 보기</a></p>
    </div>
    <ul class="gallery gallery-4">{latest}</ul>
  </div>
</section>

<section class="visit" id="visit" aria-labelledby="visit-title">
  <div class="wrap visit-inner">
    <div class="visit-text">
      <h2 class="sec-h" id="visit-title">오시는 길</h2>
      <p class="visit-addr">{esc(F['address'])}</p>
      <p class="visit-tel">사무실 <a href="tel:{esc(F['tel_link'])}">{esc(F['tel'])}</a></p>
      <p class="visit-near">진잠천 옆, 도안2 행복주택 근처에 있습니다.</p>
      <p class="btn-row"><a class="btn btn-red" href="{NAVER_MAP}" target="_blank" rel="noopener">네이버 지도</a><a class="btn btn-line" href="{KAKAO_MAP}" target="_blank" rel="noopener">카카오맵</a></p>
    </div>
    <a class="visit-map" href="{KAKAO_MAP}" target="_blank" rel="noopener"><img src="/assets/img/sub/map.png" alt="도안사랑교회 약도" width="756" height="500" loading="lazy"></a>
  </div>
</section>"""
    page("/", "", body, active=None, body_class="is-home")


# ---------------------------------------------------------------- 교회소개 · 선교

def build_intro_pages():
    for p in DATA["image_pages"]:
        name = p["path"].strip("/")
        with open(os.path.join(ROOT, "_build", "pages", name + ".html"), encoding="utf-8") as fh:
            inner = fh.read()
        active = SECTION_OF[p["path"]]
        body = page_head(p["heading"], active, p["path"], p.get("tagline", "")) + f"""
<section class="wrap sub-page sub-{esc(name)}">
{inner}</section>"""
        page(p["path"], p["title"], body, active=active, description=p["alt"][:140])


# ---------------------------------------------------------------- 앨범

def build_album():
    posts = DATA["posts"]
    cards = "".join(card(p).replace('</span>\n  </a>', f'</span>\n    <span class="card-date">{esc(p["date"])}</span>\n  </a>')
                    for p in posts)
    body = page_head("선교&전도 앨범", 2, "/album/", f"선교지와 전도 현장의 기록 {len(posts)}건") + f"""
<section class="wrap board">
  <ul class="gallery">{cards}</ul>
</section>"""
    page("/album/", "선교&전도 앨범", body, active=2, description="도안사랑교회 선교와 전도 사역 사진 앨범")

    for i, p in enumerate(posts):
        paras = "".join(f"<p>{esc(line)}</p>" for line in p["text"])
        vids = "".join(yt(v, p["title"]) for v in p["youtube"])
        imgs = "".join(
            f'<a class="photo" href="{esc(resized(f, "large"))}"><img src="{esc(resized(f, "large"))}" '
            f'alt="{esc(p["title"])} 사진 {k + 1}" loading="lazy"></a>'
            for k, f in enumerate(p["images"]))
        newer = posts[i - 1] if i > 0 else None
        older = posts[i + 1] if i + 1 < len(posts) else None
        nav = '<nav class="post-nav" aria-label="다른 글">'
        nav += (f'<a class="prev" href="/album/{older["id"]}/"><small>이전 글</small><span>{esc(older["title"])}</span></a>'
                if older else '<span class="prev"></span>')
        nav += '<a class="list" href="/album/">목록</a>'
        nav += (f'<a class="next" href="/album/{newer["id"]}/"><small>다음 글</small><span>{esc(newer["title"])}</span></a>'
                if newer else '<span class="next"></span>')
        nav += "</nav>"
        body = page_head("선교&전도 앨범", 2, "/album/") + f"""
<article class="wrap post">
  <header class="post-head">
    <h2>{esc(p['title'])}</h2>
    <p class="post-meta"><span>글쓴이 도안사랑</span><time>{esc(p['date'])}</time></p>
  </header>
  <div class="post-body">{paras}{vids}<div class="photos">{imgs}</div></div>
  {nav}
</article>"""
        desc = (" ".join(p["text"]) or p["title"])[:140]
        page(f"/album/{p['id']}/", p["title"], body, active=2, description=desc)


STORY_PLACEHOLDER = "/assets/img/site/story-placeholder.jpg"  # 사진 없는 글: 붉은 바탕에 흰 교회 로고


def story_thumb(x):
    return resized(x["images"][0], "thumb") if x["images"] else STORY_PLACEHOLDER


def build_story():
    stories = DATA["story"]
    cards = "".join(f"""<li class="card">
  <a href="/story/{x['id']}/">
    <span class="thumb"><img src="{esc(story_thumb(x))}" alt="" loading="lazy" width="350" height="350"></span>
    <span class="card-title">{esc(x['title'])}</span>
    <span class="card-date">{esc(x['date'])}</span>
  </a>
</li>""" for x in stories)
    body = page_head("사랑이야기", 3, "/story/", "도안사랑교회 공동체의 이야기") + f"""
<section class="wrap board">
  <ul class="gallery">{cards}</ul>
</section>"""
    page("/story/", "사랑이야기", body, active=3, description="도안사랑교회 이야기")

    for x in stories:
        paras = "".join(f"<p>{esc(line)}</p>" for line in x["text"])
        imgs = "".join(f'<a class="photo" href="{esc(resized(s, "large"))}"><img src="{esc(resized(s, "large"))}" alt="{esc(x["title"])} 사진 {k + 1}" loading="lazy"></a>'
                       for k, s in enumerate(x.get("images", [])))
        if imgs:
            paras = f'<div class="photos photos-wide">{imgs}</div>' + paras
        body = page_head("사랑이야기", 3, "/story/") + f"""
<article class="wrap post">
  <header class="post-head">
    <h2>{esc(x['title'])}</h2>
    <p class="post-meta"><span>글쓴이 도안사랑</span><time>{esc(x['date'])}</time></p>
  </header>
  <div class="post-body">{paras}</div>
  <nav class="post-nav" aria-label="다른 글"><span class="prev"></span><a class="list" href="/story/">목록</a><span class="next"></span></nav>
</article>"""
        share = x.get("og_image") or (resized(x["images"][0], "large") if x["images"] else None)
        og = (share, *(image_size(share) if Image else (0, 0)), x["title"]) if share else None
        page(f"/story/{x['id']}/", x["title"], body, active=3, description=" ".join(x["text"])[:140], og=og)

# ---------------------------------------------------------------- 영어 페이지

def build_home_en():
    times = "".join(
        f'<li><span class="w-name">{esc(n)}</span><span class="w-time">{esc(t)}</span>'
        f'{f"<span class=w-note>{esc(note)}</span>" if note else ""}</li>'
        for n, t, note in WORSHIP_EN)
    videos = "".join(
        f'<figure class="v-item">{yt(v["id"], VIDEO_EN.get(v["id"], v["title"]))}'
        f'<figcaption>{esc(VIDEO_EN.get(v["id"], v["title"]))}</figcaption></figure>'
        for v in DATA["home_videos"])
    latest = "".join(card(p) for p in DATA["posts"][:4])

    slides = DATA["hero"]
    photo = "".join(
        f'<div class="hero-slide is-photo" aria-hidden="true"><img src="{esc(s["image"])}" alt="" '
        f'style="object-position:{s["x"]};--mx:{s["mx"]}" loading="{"eager" if k == 0 else "lazy"}"></div>'
        for k, s in enumerate(slides))
    dots = ""
    if slides:
        labels = ["Welcome screen"] + [s["alt_en"] or f"Church photo {k + 1}" for k, s in enumerate(slides)]
        dots = ('<div class="wrap hero-dots-wrap"><div class="hero-dots" role="group" aria-label="Slides">'
                + "".join(f'<button type="button" class="hero-dot" aria-label="{esc(l)}"><span></span></button>' for l in labels)
                + '</div><p class="hero-photo-actions"><a class="btn btn-light" href="#worship">Worship Times</a>'
                + '<a class="btn btn-ghost" href="#visit">Directions</a></p>'
                + '<img class="hero-logo" src="/assets/img/sub/mark-white.svg" alt="" aria-hidden="true" width="848" height="800"></div>')
    body = f"""<section class="hero hero-en{' has-slides' if slides else ''}">
  <div class="hero-slides"><div class="hero-slide is-plain is-active"></div>{photo}</div>
  <div class="wrap hero-inner">
    <p class="hero-church">Doan Sarang Church in Daejeon, Korea</p>
    <h1 class="hero-title"><span>Loving God with all our hearts,</span> <span>loving our neighbors as ourselves</span></h1>
    <p class="hero-verse">“Love the Lord your God with all your heart, with all your soul, with all your mind, and with all your strength, and love your neighbor as yourself.” <cite>Mark 12:30–31</cite></p>
    <p class="hero-actions"><a class="btn btn-light" href="#worship">Worship Times</a><a class="btn btn-ghost" href="#visit">Directions</a></p>
  </div>
  <img class="hero-mark" src="/assets/img/sub/mark-white.svg" alt="" aria-hidden="true">
  {dots}
</section>

{event_block("en")}<section class="worship" id="worship" aria-labelledby="worship-title">
  <div class="wrap">
    <div class="sec-head">
      <h2 class="sec-h" id="worship-title">Worship Services</h2>
      <p class="sec-sub">Everyone is welcome, including first-time visitors. Services are held in Korean.</p>
    </div>
    <ul class="w-list">{times}</ul>
  </div>
</section>

<section class="welcome" aria-labelledby="welcome-title">
  <div class="wrap welcome-inner">
    <figure class="welcome-photo"><img src="/assets/img/sub/pastor.jpg" alt="Rev. Jongok Anna Kim preaching" width="256" height="326" loading="lazy"></figure>
    <div class="welcome-text">
      <h2 class="sec-h" id="welcome-title">Welcome to Doan Sarang Church. We are truly glad you are here.</h2>
      <p>Doan Sarang Church was called and founded to be a church that loves God and loves its neighbors with all its heart. We long to be a community that worships because we love God, serves within His love, and embraces and waits for our neighbors.</p>
      <p class="welcome-sign"><span>Senior Pastor</span><img src="/assets/img/sub/signature.png" alt="Jongok Anna Kim" width="114" height="56"></p>
      <a class="text-link" href="/en/welcome/">Read the full welcome</a>
    </div>
  </div>
</section>

<section class="word" aria-labelledby="word-title">
  <div class="wrap">
    <div class="sec-head sec-head-row">
      <h2 class="sec-h" id="word-title">Sermons and Videos</h2>
      <p class="sec-links"><a class="text-link" href="{esc(SERMON_URL)}" target="_blank" rel="noopener">All sermon videos (Korean)</a><a class="text-link" href="{esc(JANNA_URL)}" target="_blank" rel="noopener">J Anna Broadcast</a></p>
    </div>
    <div class="v-grid">{videos}</div>
  </div>
</section>

<section class="mission" aria-labelledby="mission-title">
  <div class="wrap mission-inner">
    <figure class="mission-photo"><img src="/assets/img/sub/mission-home.jpg" alt="Our mission team with villagers at a mission field in Kenya" width="960" height="720" loading="lazy"></figure>
    <div class="mission-text">
      <h2 class="sec-h" id="mission-title">Sharing Love to the Ends of the Earth</h2>
      <p class="mission-verse">“You are witnesses of these things.” <cite>Luke 24:48</cite></p>
      <dl class="m-groups">
        <div><dt>Military</dt><dd>Loving People</dd></div>
        <div><dt>Overseas</dt><dd>Kenya, Rwanda, West Africa</dd></div>
        <div><dt>Campus</dt><dd>KAIST, DGIST, Chungnam National University, Mokwon University</dd></div>
      </dl>
      <a class="text-link" href="/en/missionization/">Learn about our mission fields</a>
    </div>
  </div>
</section>

<section class="latest" aria-labelledby="latest-title">
  <div class="wrap">
    <div class="sec-head sec-head-row">
      <h2 class="sec-h" id="latest-title">Mission and Outreach Album</h2>
      <p class="sec-links"><a class="text-link" href="/album/" hreflang="ko">View all (in Korean)</a></p>
    </div>
    <ul class="gallery gallery-4" lang="ko">{latest}</ul>
  </div>
</section>

<section class="visit" id="visit" aria-labelledby="visit-title">
  <div class="wrap visit-inner">
    <div class="visit-text">
      <h2 class="sec-h" id="visit-title">Directions</h2>
      <p class="visit-addr">{esc(ADDRESS_EN)}</p>
      <p class="visit-tel">Office <a href="tel:{esc(TEL_EN_LINK)}">{esc(TEL_EN)}</a></p>
      <p class="visit-near">Next to Jinjamcheon Stream, near Doan 2 Happy Housing.</p>
      <p class="btn-row"><a class="btn btn-red" href="{GOOGLE_MAP}" target="_blank" rel="noopener">Google Maps</a><a class="btn btn-line" href="{NAVER_MAP}" target="_blank" rel="noopener">Naver Map</a><a class="btn btn-line" href="{KAKAO_MAP}" target="_blank" rel="noopener">Kakao Map</a></p>
    </div>
    <a class="visit-map" href="{GOOGLE_MAP}" target="_blank" rel="noopener"><img src="/assets/img/sub/map.png" alt="Map of Doan Sarang Church" width="756" height="500" loading="lazy"></a>
  </div>
</section>"""
    page("/en/", "", body, active=None, body_class="is-home is-en")


def build_intro_pages_en():
    for p in PAGES_EN:
        with open(os.path.join(ROOT, "_build", "pages_en", p["src"] + ".html"), encoding="utf-8") as fh:
            inner = fh.read()
        active = SECTION_OF_EN[p["path"]]
        body = page_head(p["heading"], active, p["path"], p.get("tagline", "")) + f"""
<section class="wrap sub-page sub-{esc(p['src'])}">
{inner}</section>"""
        page(p["path"], p["title"], body, active=active, body_class="is-en", description=p["desc"])


def build_redirects():
    os.makedirs(os.path.join(ROOT, "index"), exist_ok=True)
    with open(os.path.join(ROOT, "index", "index.html"), "w", encoding="utf-8") as fh:
        fh.write('<!DOCTYPE html><meta charset="utf-8"><meta http-equiv="refresh" content="0; url=/">'
                 '<link rel="canonical" href="/"><script>location.replace("/")</script><a href="/">도안사랑교회</a>')


def build_404():
    body = """<section class="wrap notfound">
  <h1 class="page-title">페이지를 찾을 수 없습니다</h1>
  <p>주소가 바뀌었거나 없는 페이지예요.</p>
  <p><a class="btn btn-red" href="/">대문으로 가기</a></p>
</section>"""
    page("/404/", "페이지를 찾을 수 없습니다", body)


def build_sitemap():
    urls = ["/"] + [p["path"] for p in DATA["image_pages"]] + ["/en/"] + [p["path"] for p in PAGES_EN] + ["/album/", "/story/"] + [f"/story/{x['id']}/" for x in DATA["story"]] + [f"/album/{p['id']}/" for p in DATA["posts"]]
    body = "".join(f"<url><loc>{SITE}{u}</loc></url>" for u in urls)
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as fh:
        fh.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>\n')
    with open(os.path.join(ROOT, "robots.txt"), "w", encoding="utf-8") as fh:
        fh.write(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")


if __name__ == "__main__":
    build_sitemap()
    build_home()
    build_intro_pages()
    build_home_en()
    build_intro_pages_en()
    build_album()
    build_story()
    build_redirects()
    build_404()
    print("built")
