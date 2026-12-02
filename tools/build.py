#!/usr/bin/env python3
"""Generate the static site pages from assets/js/apps-data.js and tools/seo.json.

Run:  python3 tools/build.py
The footer contact line comes from the SITE_CONTACT_EMAIL environment variable.
Do not edit the generated HTML or sitemap.xml by hand.
"""
import hashlib
import json
import os
import re
import struct
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://seunghoon-kam.github.io"
YEAR = 2026
CONTACT = os.environ.get("SITE_CONTACT_EMAIL", "").strip()
LANGS = ("en", "ko")
CSS_VERSION = hashlib.md5((ROOT / "assets/css/style.css").read_bytes()).hexdigest()[:8]
# Search Console ownership tag for the root page. Keep it, or verification is lost.
GOOGLE_VERIFICATION = "HEcikb4TExFwgKP346WP6cUNvgYweTplcbcMYgx-Nco"
T = {
    "en": {"subtitle": "Mobile App Developer", "back": "Back to Apps", "shots": "Screenshots",
           "shot": "screenshot", "icon": "icon",
           "home_title": "Kevin Kam - Apps for iOS, Android and macOS",
           "home_desc": "Apps by Kevin Kam: puzzle and party games, utilities, learning and daily-reading apps for iOS, Android and macOS.",
           "locale": "en_US", "faq": "FAQ", "other": "한국어", "portfolio": "Portfolio"},
    "ko": {"subtitle": "모바일 앱 개발자", "back": "앱 목록으로", "shots": "스크린샷",
           "shot": "스크린샷", "icon": "아이콘",
           "home_title": "Kevin Kam 앱 모음 - 퍼즐 게임·유틸리티·학습 앱",
           "home_desc": "네모네모로직, 스도쿠, 오목, 소음 측정기, 돌림판 등 Kevin Kam이 만든 iOS·Android·macOS 앱 모음.",
           "locale": "ko_KR", "faq": "자주 묻는 질문", "other": "English", "portfolio": "포트폴리오"},
}


def load_apps():
    src = (ROOT / "assets/js/apps-data.js").read_text(encoding="utf-8")
    # The array must stay strict JSON (double quotes, no trailing commas, no comments).
    return json.loads(src[src.index("["):src.rindex("]") + 1])


def e(text):
    return escape(str(text), quote=True)


def home_path(lang):
    return "/" if lang == "en" else "/ko/"


def portfolio_path(lang):
    return f"{home_path(lang)}portfolio/"


def app_path(lang, slug):
    return f"{home_path(lang)}apps/{slug}/"


def name_of(app, lang):
    return (lang == "ko" and app.get("nameKo")) or app["name"]


def blurb_of(app, lang):
    return (lang == "ko" and app.get("descriptionKo")) or app["description"]


def local(path):
    """'./assets/x.jpg' -> '/assets/x.jpg'."""
    return path[1:] if path.startswith("./") else path


def jpeg_size(path):
    data = path.read_bytes()
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            height, width = struct.unpack(">HH", data[i + 5:i + 9])
            return width, height
        if marker == 0xFF:
            i += 1
        elif marker == 0x01 or 0xD0 <= marker <= 0xD9:
            i += 2
        else:
            i += 2 + struct.unpack(">H", data[i + 2:i + 4])[0]
    return None


def platforms(app):
    """[(label, store url)] for the stores this app is listed in."""
    found = []
    if app.get("appStoreUrl"):
        label = "macOS" if app.get("appStorePlatform") == "macos" else "iOS"
        found.append((label, app["appStoreUrl"]))
    if app.get("playStoreUrl"):
        found.append(("Android", app["playStoreUrl"]))
    return found


def store_links(app, lang):
    return "\n".join(
        f'<a href="{e(url)}" target="_blank" rel="noopener" class="btn btn-primary" '
        f'aria-label="{e(name_of(app, lang))} {label}">{label}</a>'
        for label, url in platforms(app))


def icon_img(app, lang, css, size, extra=""):
    # Google Play intermittently rejects icon requests that carry a referrer.
    fallback = "this.outerHTML='<span class=app-icon-fallback>'+this.dataset.icon+'</span>'"
    return (f'<img src="{e(app["appIconUrl"])}" alt="{e(name_of(app, lang))} {T[lang]["icon"]}" class="{css}" '
            f'width="{size}" height="{size}" referrerpolicy="no-referrer" '
            f'data-icon="{e(app.get("icon", ""))}" onerror="{e(fallback)}"{extra}>')


def page(lang, paths, title, description, image, header, body, jsonld):
    """paths maps each language to the URL path of this same page."""
    t = T[lang]
    url = SITE + paths[lang]
    other = "ko" if lang == "en" else "en"
    # Every path in the page is relative, so the files also work when opened from disk.
    prefix = "../" * paths[lang].count("/", 1) or "./"
    switch = (f'<a href="{paths[other]}" lang="{other}" hreflang="{other}" '
              f'onclick="try{{sessionStorage.lang=\'{other}\'}}catch(e){{}}">{t["other"]}</a>')
    alternates = "\n".join(
        f'    <link rel="alternate" hreflang="{code}" href="{SITE}{paths[code]}">' for code in LANGS)
    og_image = f'''
    <meta property="og:image" content="{e(image)}">
    <meta name="twitter:image" content="{e(image)}">''' if image else ""
    # Korean browsers see Korean, all others English. A language picked in the footer wins for that visit.
    # Search crawlers are never redirected: they browse as English and would lose the Korean pages.
    redirect = f'''
    <script>
    (function () {{
        if (/bot|crawl|spider|slurp|yeti|google|bing|daum/i.test(navigator.userAgent)) return;
        var chosen;
        try {{ chosen = sessionStorage.lang; }} catch (e) {{}}
        var wanted = chosen || ((navigator.language || "").toLowerCase().indexOf("ko") === 0 ? "ko" : "en");
        if (wanted !== "{lang}") {{
            location.replace("{prefix}{paths[other][1:]}" + (location.protocol === "file:" ? "index.html" : ""));
        }}
    }})();
    </script>'''
    contact = f'\n            <p class="contact">Contact: <a href="mailto:{e(CONTACT)}">{e(CONTACT)}</a></p>' if CONTACT else ""
    ld = json.dumps(jsonld, ensure_ascii=False).replace("<", "\\u003c")
    verify = (f'\n    <meta name="google-site-verification" content="{GOOGLE_VERIFICATION}">'
              if paths[lang] == "/" else "")
    html = f'''<!DOCTYPE html>
<html lang="{lang}">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{e(title)}</title>
    <meta name="description" content="{e(description)}">{verify}
    <link rel="canonical" href="{url}">
{alternates}
    <link rel="alternate" hreflang="x-default" href="{SITE}{paths["en"]}">
    <meta property="og:type" content="website">
    <meta property="og:site_name" content="Kevin Kam">
    <meta property="og:locale" content="{t["locale"]}">
    <meta property="og:title" content="{e(title)}">
    <meta property="og:description" content="{e(description)}">
    <meta property="og:url" content="{url}">
    <meta name="twitter:card" content="summary">{og_image}
    <link rel="stylesheet" href="/assets/css/style.css?v={CSS_VERSION}">{redirect}
    <script type="application/ld+json">{ld}</script>
</head>
<body>
    {header}

    <main>
        <div class="container">
{body}
        </div>
    </main>

    <footer>
        <div class="container">
            <p>&copy; {YEAR} Kevin Kam. All rights reserved.</p>{contact}
            <p class="contact">{switch}</p>
        </div>
    </footer>
    <script>
    // Opened from disk, a folder link would show a file list instead of the page.
    if (location.protocol === "file:") {{
        document.querySelectorAll('a[href$="/"]:not([href^="http"])').forEach(function (a) {{
            a.setAttribute("href", a.getAttribute("href") + "index.html");
        }});
    }}
    </script>
</body>
</html>
'''
    return re.sub(r'(href|src)="/([^"]*)"', lambda m: f'{m[1]}="{prefix + m[2]}"', html)


def app_page(app, meta, lang):
    t, slug = T[lang], app["slug"]
    name = name_of(app, lang)
    m = meta[lang]
    description = (m.get("body")
                   or (lang == "ko" and app.get("storeDescriptionKo"))
                   or app.get("storeDescription")
                   or blurb_of(app, lang))

    shots = []
    for i, shot in enumerate(app.get("screenshots", []), 1):
        src = local(shot)
        size = jpeg_size(ROOT / src.lstrip("/"))
        dims = f' width="{size[0]}" height="{size[1]}"' if size else ""
        lazy = ' loading="lazy"' if i > 2 else ""
        shots.append(f'<img src="{e(src)}" alt="{e(name)} {t["shot"]} {i}" class="screenshot-img"{dims}{lazy}>')
    shots_html = f'''
                <div class="app-detail-screenshots">
                    <h2>{t["shots"]}</h2>
                    <div class="screenshot-scroll">
                        {"".join(shots)}
                    </div>
                </div>''' if shots else ""

    guide_html = ""
    if m.get("guide"):
        g = m["guide"]
        steps = "".join(f"<li>{e(step)}</li>" for step in g["steps"])
        faq = "".join(f"<h3>{e(q)}</h3><p>{e(a)}</p>" for q, a in g["faq"])
        guide_html = f'''
                <section class="app-guide">
                    <h2>{e(g["howto"])}</h2>
                    <ol>{steps}</ol>
                    <h2>{t["faq"]}</h2>
                    {faq}
                </section>'''

    header = f'''<header class="detail-header">
        <div class="container">
            <a href="{home_path(lang)}" class="back-link">&larr; {t["back"]}</a>
        </div>
    </header>'''
    body = f'''            <article class="app-detail">
                <div class="app-detail-header">
                    <div class="app-detail-icon">
                        {icon_img(app, lang, "app-detail-icon-img", 120)}
                    </div>
                    <div class="app-detail-info">
                        <h1>{e(name)}</h1>
                        <div class="app-detail-links">
                            {store_links(app, lang)}
                        </div>
                    </div>
                </div>{shots_html}
                <p class="app-detail-description">{e(description)}</p>{guide_html}
            </article>'''

    jsonld = {
        "@context": "https://schema.org", "@type": "SoftwareApplication",
        "name": name, "description": m["description"], "inLanguage": lang,
        "url": SITE + app_path(lang, slug), "image": app["appIconUrl"],
        "operatingSystem": ", ".join(label for label, _ in platforms(app)),
        "applicationCategory": meta["category"],
        "screenshot": [SITE + local(s) for s in app.get("screenshots", [])],
        "installUrl": [url for _, url in platforms(app)],
        "author": {"@type": "Person", "name": "Kevin Kam"},
    }
    if meta.get("free"):
        jsonld["offers"] = {"@type": "Offer", "price": "0", "priceCurrency": "USD"}
    paths = {code: app_path(code, slug) for code in LANGS}
    return page(lang, paths, m["title"], m["description"], app["appIconUrl"], header, body, jsonld)


def home_page(apps, lang):
    t = T[lang]
    cards = []
    for app in apps:
        name = name_of(app, lang)
        cards.append(f'''                <div class="app-card clickable">
                    <div class="app-icon">
                        {icon_img(app, lang, "app-icon-img", 80, ' loading="lazy"')}
                    </div>
                    <h2><a class="card-link" href="{app_path(lang, app["slug"])}">{e(name)}</a></h2>
                    <p>{e(blurb_of(app, lang))}</p>
                    <div class="app-links">
                        {store_links(app, lang)}
                    </div>
                </div>''')
    header = f'''<header>
        <div class="container">
            <h1>Kevin Kam</h1>
            <p class="subtitle">{t["subtitle"]}</p>
            <div class="social-links">
                <a href="https://shkam.tistory.com/" target="_blank" rel="noopener noreferrer" aria-label="Tistory" class="social-link tistory">
                    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                        <text x="50%" y="50%" dominant-baseline="central" text-anchor="middle" font-family="Arial, sans-serif" font-size="18" font-weight="bold" fill="currentColor">T</text>
                    </svg>
                </a>
                <a href="{portfolio_path(lang)}" aria-label="{t["portfolio"]}" title="{t["portfolio"]}" class="social-link portfolio">
                    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" xmlns="http://www.w3.org/2000/svg">
                        <rect x="3" y="7" width="18" height="13" rx="2"/>
                        <path d="M9 7V5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2"/>
                        <path d="M3 13h18"/>
                    </svg>
                </a>
            </div>
        </div>
    </header>'''
    body = '            <section class="apps-grid">\n' + "\n".join(cards) + "\n            </section>"
    jsonld = {
        "@context": "https://schema.org", "@type": "ItemList",
        "itemListElement": [
            {"@type": "ListItem", "position": i, "url": SITE + app_path(lang, a["slug"]), "name": name_of(a, lang)}
            for i, a in enumerate(apps, 1)],
    }
    paths = {code: home_path(code) for code in LANGS}
    return page(lang, paths, t["home_title"], t["home_desc"], None, header, body, jsonld)


def store_row(project):
    links = "".join(
        f'<a href="{e(url)}" target="_blank" rel="noopener">{e(label)}</a>' for label, url in project.get("links", []))
    return f'\n                        <p class="pf-links">{links}</p>' if links else ""


def portfolio_page(pf, lang):
    t, m = T[lang], pf[lang]
    header = f'''<header class="detail-header">
        <div class="container">
            <a href="{home_path(lang)}" class="back-link">&larr; {t["back"]}</a>
        </div>
    </header>'''
    stats = "".join(f'<li><strong>{e(n)}</strong><span>{e(label)}</span></li>' for n, label in m["stats"])
    skills = "".join(f"<dt>{e(k)}</dt><dd>{e(v)}</dd>" for k, v in m["skills"])
    projects = "".join(
        f'''
                    <div class="pf-project">
                        <h3>{e(p["name"])}</h3>
                        <p class="pf-company">{e(p["company"])}</p>
                        <p class="pf-tag">{e(p["tag"])}</p>
                        <ul>{"".join(f"<li>{e(x)}</li>" for x in p["points"])}</ul>{store_row(p)}
                    </div>''' for p in m["projects"])
    earlier = "".join(f"<li>{e(x)}</li>" for x in m["earlier"])
    career = "".join(f"<li><span>{e(y)}</span>{e(d)}</li>" for y, d in m["career"])
    certs = "".join(f"<li>{e(x)}</li>" for x in m["certs"])
    body = f'''            <article class="app-detail portfolio">
                <h1>Kevin Kam</h1>
                <p class="pf-role">{e(m["role"])}</p>
                <p class="app-detail-description">{e(m["summary"])}</p>
                <ul class="pf-stats">{stats}</ul>
                <section class="pf-section">
                    <h2>{e(m["h_skills"])}</h2>
                    <dl class="pf-skills">{skills}</dl>
                </section>
                <section class="pf-section">
                    <h2>{e(m["h_projects"])}</h2>{projects}
                </section>
                <section class="pf-section">
                    <h2>{e(m["h_personal"])}</h2>
                    <p>{e(m["personal"])}</p>
                    <p><a class="btn btn-primary" href="{home_path(lang)}">{e(m["personal_link"])}</a></p>
                </section>
                <section class="pf-section">
                    <h2>{e(m["h_earlier"])}</h2>
                    <ul class="pf-plain">{earlier}</ul>
                </section>
                <section class="pf-section">
                    <h2>{e(m["h_career"])}</h2>
                    <ul class="pf-career">{career}</ul>
                </section>
                <section class="pf-section">
                    <h2>{e(m["h_certs"])}</h2>
                    <ul class="pf-plain">{certs}</ul>
                </section>
                <section class="pf-section">
                    <h2>{e(m["h_work"])}</h2>
                    <p>{e(m["work"])}</p>
                </section>
            </article>'''
    jsonld = {
        "@context": "https://schema.org", "@type": "ProfilePage", "inLanguage": lang,
        "mainEntity": {
            "@type": "Person", "name": "Kevin Kam", "jobTitle": m["role"], "url": SITE + portfolio_path(lang),
            "knowsAbout": ["iOS", "Android", "macOS", "Swift", "Objective-C", "Kotlin", "Flutter", "Bluetooth Low Energy"],
        },
    }
    paths = {code: portfolio_path(code) for code in LANGS}
    return page(lang, paths, m["title"], m["description"], None, header, body, jsonld)


def sitemap(apps):
    groups = [{code: home_path(code) for code in LANGS}, {code: portfolio_path(code) for code in LANGS}]
    groups += [{code: app_path(code, a["slug"]) for code in LANGS} for a in apps]
    urls = []
    for paths in groups:
        links = "".join(
            f'<xhtml:link rel="alternate" hreflang="{c}" href="{SITE}{paths[c]}"/>' for c in LANGS)
        urls += [f"  <url><loc>{SITE}{paths[c]}</loc>{links}</url>" for c in LANGS]
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
            + "\n".join(urls) + "\n</urlset>\n")


def write(rel, text):
    target = ROOT / rel.lstrip("/")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def main():
    apps = load_apps()
    seo = json.loads((ROOT / "tools/seo.json").read_text(encoding="utf-8"))
    missing = [a["slug"] for a in apps if a["slug"] not in seo]
    if missing:
        raise SystemExit(f"Add these slugs to tools/seo.json: {', '.join(missing)}")
    portfolio = json.loads((ROOT / "tools/portfolio.json").read_text(encoding="utf-8"))
    for lang in LANGS:
        write(home_path(lang) + "index.html", home_page(apps, lang))
        write(portfolio_path(lang) + "index.html", portfolio_page(portfolio, lang))
        for app in apps:
            write(app_path(lang, app["slug"]) + "index.html", app_page(app, seo[app["slug"]], lang))
    write("sitemap.xml", sitemap(apps))
    write("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")
    print(f"Built {len(apps)} apps x {len(LANGS)} languages")
    if not CONTACT:
        print("WARNING: SITE_CONTACT_EMAIL is not set, so pages have no contact line. Do not publish yet.")


if __name__ == "__main__":
    main()
