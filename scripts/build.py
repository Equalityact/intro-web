"""Render the approved manuscript; keep editorial copy in content/manuscript.json."""
import json
import re
import random
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "public"
OUT.mkdir(parents=True, exist_ok=True)
COPY = json.loads((ROOT / "content/manuscript.json").read_text(encoding="utf-8"))
PAGES = COPY["pages"]
HOME = COPY["home"]
SCENE_ILLUSTRATIONS = json.loads((ROOT / "content/scene-illustrations.json").read_text(encoding="utf-8"))
LINKS = COPY["links"]
EXT = 'target="_blank" rel="noopener noreferrer"'
h = escape


def wavy_emphasis(value, tag="span", tone="pink"):
    return f'<{tag} class="reading-highlight reading-highlight--{tone}" data-underline>{h(value)}<svg viewBox="0 0 300 14" preserveAspectRatio="none" aria-hidden="true" focusable="false"><path pathLength="1" d="M 2 8 C 22 -1 38 17 57 8 S 91 -1 111 8 S 145 17 166 8 S 201 -1 222 8 S 262 17 298 5"/></svg></{tag}>'


def reading_emphasis(tag, value):
    choices = {item["phrase"]: item for item in COPY.get("reading_emphasis", []) if tag in item["tags"]}
    if not choices:
        return h(value)
    pattern = "|".join(re.escape(phrase) for phrase in sorted(choices, key=len, reverse=True))
    fragments = []
    cursor = 0
    for match in re.finditer(pattern, value):
        tone = choices[match[0]]["tone"] if choices[match[0]]["tone"] in ("yellow", "purple", "pink-soft", "purple-soft", "yellow-soft") else "pink"
        fragments.extend([h(value[cursor:match.start()]), f'<span class="reading-highlight reading-highlight--{tone} reading-highlight--straight" data-underline>{h(match[0])}</span>'])
        cursor = match.end()
    fragments.append(h(value[cursor:]))
    return "".join(fragments)


def prose(tag, value, attrs=""):
    """Mark manuscript text so checks can detect unapproved editorial additions."""
    bound_key = next((key for key, text in HOME.items() if isinstance(text, str) and text == value and key not in ('slogan', 'slogan_lines')), None)
    if bound_key:
        attrs += f' data-home-field="{bound_key}"'
    suffix = f' {attrs}' if attrs else ''
    content = reading_emphasis(tag, value)
    if (tag in ("h2", "h3") or 'class="callout-title"' in attrs) and "사회적 합의" in value and "아직" in value:
        circle = '<span class="pen-circle" data-circle>아직<svg viewBox="0 0 120 64" preserveAspectRatio="none" aria-hidden="true" focusable="false"><path pathLength="1" d="M 103 13 C 76 -2 19 2 9 25 C -3 52 39 64 83 56 C 118 50 127 21 102 12 C 91 8 79 7 71 8"/></svg></span>'
        content = content.replace("아직", circle, 1)
    return f'<{tag} data-manuscript{suffix}>{content}</{tag}>'


def paragraphs(values, attrs=""):
    return "".join(prose("p", value, attrs) for value in values)


def emphasised_paragraph(value, phrase):
    before, match, after = value.partition(phrase)
    if not match:
        raise ValueError("Emphasis must match existing copy")
    return f'<p data-manuscript>{h(before)}<strong>{h(match)}</strong>{h(after)}</p>'


def external(url, label, classes=""):
    return f'<a href="{h(url)}" class="{classes}" {EXT}>{prose("span", label)} <span aria-hidden="true">↗</span></a>'


def grounds_html():
    items = []
    arrangement = random.Random(47)
    for index, value in enumerate(HOME["grounds"]):
        shapes = ("circle", "square", "triangle") if len(value) <= 4 else ("circle", "square") if len(value) <= 8 else ("square",)
        shape = arrangement.choice(shapes)
        tone = arrangement.choice(("pink", "purple-soft", "yellow", "pink-soft", "purple", "yellow-soft"))
        length_class = " ground--long" if len(value) > 8 else " ground--medium" if len(value) > 4 else ""
        label = '<span class="ground-label--gender" data-manuscript>성별<br>정체성</span>' if value == "성별정체성" else prose("span", value)
        items.append(f'<li class="ground ground--{shape} ground--{tone}{length_class}">{label}</li>')
    return '<ul class="grounds">' + "".join(items) + "</ul>"


def linked_paragraphs(item):
    result = ""
    groups = item.get("paragraph_links", [[] for _ in item["paragraphs"]])
    for value, links in zip(item["paragraphs"], groups):
        cursor = 0
        fragments = []
        for link in links:
            start, end = link["start"], link["end"]
            if not cursor <= start < end <= len(value) or value[start:end] != link["text"]:
                raise ValueError("Timeline link range does not match its manuscript text")
            fragments.append(h(value[cursor:start]))
            fragments.append(f'<a data-manuscript-link href="{h(link["url"])}" {EXT}>{h(value[start:end])}</a>')
            cursor = end
        fragments.append(h(value[cursor:]))
        result += '<p data-manuscript>' + "".join(fragments) + '</p>'
    return result


def page_hero(filename, toc=(), controls=""):
    _, number, short, title = next(page for page in PAGES if page[0] == filename)
    links = "".join(f'<li><a href="#{ident}">{prose("span", label)}</a></li>' for ident, label in toc)
    introduction = COPY["page_introductions"][filename]
    lead_html = prose("p", introduction, 'class="lead"')
    toc_attrs = ' data-timeline-toc' if filename == "timeline.html" else ""
    toc_html = f'<ul class="page-toc" aria-label="이 페이지의 내용"{toc_attrs}>{links}</ul>' if links else ""
    hero_tone = {"about.html": "bright-pink", "scenes.html": "bright-purple", "why.html": "bright-yellow", "qna.html": "bright-pink", "timeline.html": "bright-purple", "resources.html": "bright-yellow"}.get(filename)
    hero_class = f"page-hero page-hero--{hero_tone}" if hero_tone else "page-hero"
    return f'''<section class="{hero_class}"><div class="wrap">
  {prose("h1", title)}{lead_html}{toc_html}{controls}
</div></section>'''



def layout(filename, title, description, body):
    navigation = "".join(
        f'<li><a href="{name}"' + (' aria-current="page"' if name == filename else "") + f'>{prose("span", short)}</a></li>'
        for name, _, short, _ in PAGES
    )
    site_title = HOME["name"] if filename == "index.html" else f'{title} · {HOME["name"]}'
    timeline_script = '<script src="assets/js/manuscript.js" defer></script>\n'
    section_menu = ""
    if filename == "index.html":
        section_links = "".join(f'<li><a href="#{ident}"><span aria-hidden="true">{index:02d}</span>{prose("span", label)}</a></li>' for index, (ident, label) in enumerate(HOME["section_navigation"], 1))
        section_menu = f'''<nav class="section-jump" aria-label="메인 페이지 섹션">
  <ol id="home-section-links">{section_links}</ol>
</nav>'''
    social_links = "".join(
        f'<a href="{h(LINKS[key])}" aria-label="{label}" {EXT}><span class="social-icon social-icon--{key}" aria-hidden="true"></span></a>'
        for key, label in (("facebook", "페이스북"), ("instagram", "인스타그램"), ("twitter", "X"))
    )
    return f'''<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{h(site_title)}</title>
<meta name="description" content="{h(description)}">
<meta property="og:title" content="{h(site_title)}">
<meta property="og:description" content="{h(description)}">
<meta property="og:type" content="website">
<meta property="og:image" content="https://intro-web-git-review-manuscript-update-equalityact.vercel.app/assets/images/og-image.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="차별금지법 한눈에 보기">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="https://intro-web-git-review-manuscript-update-equalityact.vercel.app/assets/images/og-image.png">
<meta name="theme-color" content="#7056BE">
<link rel="stylesheet" href="assets/css/style.css">
<link rel="icon" href="/favicon.ico" sizes="32x32">
<link rel="icon" href="/favicon.svg" type="image/svg+xml" sizes="any">
</head>
<body>
<a class="skip" href="#main">본문으로 바로가기</a>
<header class="site-header"><div class="wrap">
  <a class="wordmark" href="index.html"><img class="site-logo" src="assets/images/site-logo.svg" width="48" height="36" alt="">{prose("span", HOME["wordmark"])}</a>
  <button class="menu-toggle" type="button" aria-controls="gnb" aria-expanded="false">메뉴</button>
  <nav class="gnb" id="gnb" aria-label="주요 메뉴"><ul>{navigation}</ul></nav>
</div></header>
<main id="main">{body}</main>
{section_menu}
<footer class="site-footer"><div class="wrap"><div class="footer-grid">
  {prose("p", HOME["name"], 'class="footer-name"')}
  <dl class="footer-info">
    <dt>제작</dt><dd>{prose("span", "차별금지법제정연대")} · {external(LINKS["home"], "equalityact.kr", "footer-button")}</dd>
    <dt>SNS</dt><dd class="footer-social">{social_links}</dd>
    <dt>이메일</dt><dd><a href="mailto:equalact2017@gmail.com">{prose("span", "equalact2017@gmail.com")}</a></dd>
    <dt>후원</dt><dd>{external(LINKS["donate"], "후원하기", "footer-button")}{prose("span", "우리은행 1006‒201‒507617 차별금지법제정연대")}</dd>
  </dl>
</div></div></footer>
<div class="toast" id="toast" role="status" aria-live="polite"></div>
<script src="assets/js/main.js" defer></script>
{timeline_script}</body>
</html>
'''


def areas_html():
    destinations = {"고용 영역": "work", "교육 영역": "school", "재화·용역 영역": "service", "행정서비스 영역": "public"}
    cards = ""
    for line in COPY["about"][3]["paragraphs"][1:]:
        match = re.fullmatch(r"(.+?) : (.+) \((.+)\)", line)
        name, description, area = match.groups()
        cards += f'<li><a href="scenes.html#{destinations[area]}">{prose("b", name)}{prose("span", description, "class=\"area-description\"")}{prose("span", area, "class=\"tag\"")}</a></li>'
    return f'<ul class="area-list visual">{cards}</ul>'


about_blocks = ""
for index, block in enumerate(COPY["about"], 1):
    if block["id"] == "grounds":
        values = block["paragraphs"]
        body = prose("p", values[0]) + grounds_html() + prose("p", values[-1])
    elif block["id"] == "areas":
        body = prose("p", block["paragraphs"][0]) + areas_html()
    else:
        body = paragraphs(block["paragraphs"])
    about_blocks += f'''<article class="block" id="{block["id"]}">
  <div class="block-head"><span class="num" aria-hidden="true">{index:02d}</span>{prose("h2", block["title"])}</div>
  <div class="block-body">{body}</div>
</article>'''
about_body = page_hero("about.html", toc=[(b["id"], b["title"]) for b in COPY["about"]])
about_body += f'<section class="section" data-doc-about><div class="wrap">{about_blocks}</div></section>'

def scene_image(artwork, class_name):
    if not artwork:
        return ""
    return (
        f'<img class="{class_name}" src="{h(artwork["src"])}" '
        f'width="{artwork["width"]}" height="{artwork["height"]}" '
        f'alt="{h(artwork["alt"])}" loading="lazy" decoding="async">'
    )


scene_sections = ""
scene_tabs = ""
comparison = COPY["scene_comparison"]
for scene in COPY["scenes"]:
    sid = scene["id"]
    artwork = SCENE_ILLUSTRATIONS.get(sid, {})
    case_artwork = artwork.get("cases", [])
    scene_tabs += f'<button type="button" id="tab-{sid}" role="tab" aria-controls="{sid}" aria-selected="false" tabindex="-1">{prose("span", scene["title"])}</button>'
    cards = ""
    for index, after in enumerate(scene["items"], 1):
        portrait = scene_image(case_artwork[index - 1], "scene-case-illustration") if index <= len(case_artwork) else ""
        cards += f'''<article class="scene-comparison" aria-labelledby="compare-{sid}-{index}">
  {prose("h4", after, f'class="scene-case-title" id="compare-{sid}-{index}"')}{portrait}
</article>'''
    for index, portrait in enumerate(case_artwork[len(scene["items"]):], len(scene["items"]) + 1):
        cards += f'<template data-scene-case="compare-{sid}-{index}">{scene_image(portrait, "scene-case-illustration")}</template>'
    card_class = "scene-cards"
    intro_paragraphs = scene.get("paragraphs", [])
    band = ""
    introduction = ""
    if intro_paragraphs:
        band = f'<div class="tag scene-area-band">{prose("span", intro_paragraphs[0])}{prose("span", intro_paragraphs[1], 'class="scene-area-scope"')}</div>'
        introduction = paragraphs(intro_paragraphs[2:])
    area_title = f'<h3 class="scene-area-title" id="{sid}-title" data-manuscript>{wavy_emphasis(scene["title"])}</h3>'
    image = scene_image(artwork, "scene-area-illustration")
    scene_sections += f'<section class="scene-panel" id="{sid}" aria-labelledby="{sid}-title">{image}<div class="scene-area-details"><div class="scene-area-heading">{area_title}{band}</div><div class="reading">{introduction}</div></div><div class="{card_class}">{cards}</div></section>'
scene_controls = f'<div class="scene-selector" role="tablist" aria-label="일상 장면 선택" hidden>{scene_tabs}</div>'
scenes_body = page_hero("scenes.html", controls=scene_controls)
scenes_body += f'''<section class="section" aria-labelledby="comparison-title"><div class="wrap">
{prose("h2", comparison["title"], 'class="section-title comparison-title" id="comparison-title"')}
<div class="scene-panels" data-doc-scenes>{scene_sections}</div>
</div></section>'''

survey_rows = []
for value, institution, date, url in HOME["surveys"]:
    number = value.removesuffix("%")
    survey_rows.append(f'''<div class="rate-row">
  <div class="rate-label">{external(url, institution)}{prose("strong", value)}</div>
  <div class="rate-track" aria-hidden="true"><div class="rate-fill" style="--value:{number}%"></div></div>
  <div class="scale" aria-hidden="true"><span>0%</span><span>100%</span></div>
  {prose("p", date, 'class="rate-source"')}
</div>''')


def survey_card(label):
    return f'<div class="survey">{prose("h3", label)}{"".join(survey_rows[:2])}<div class="survey-context">{survey_rows[2]}</div></div>'


def home_survey_card(label):
    rows = []
    for (_, institution, date, url), values in zip(HOME["surveys"][:2], HOME["survey_values"]):
        segments = "".join(f'<span class="survey-segment response-{index}" style="width:{value}%"></span>' for index, value in enumerate(values))
        legend = "".join(f'<li><span class="survey-key response-{index}" aria-hidden="true"></span>{prose("span", label)} <strong>{value}%</strong></li>' for index, (label, value) in enumerate(zip(HOME["survey_responses"], values)))
        rows.append(f'''<div class="rate-row">
  <div class="rate-label">{external(url, institution)}</div>
  {prose("p", date, 'class="rate-source"')}
  <div class="survey-track" aria-hidden="true">{segments}</div>
  <ul class="survey-legend">{legend}</ul>
</div>''')
    return f'<div class="survey home-survey">{prose("h3", label)}{"".join(rows)}</div>'


surveys = home_survey_card(HOME["source_label"])
why_surveys = home_survey_card(COPY["why_survey_table_title"])
dots = '<div class="dots" aria-hidden="true">' + "<span></span>" * 14 + "</div>"


def recommendation_card(include_title=True):
    number = f'<p class="big-number" data-manuscript data-home-field="recommendation_value">{h(HOME["recommendation_value"].removesuffix("차례"))}<small>차례</small></p>'
    title = prose("h3", HOME["recommendation_title"]) if include_title else ""
    caption = prose("p", HOME["recommendation_caption"], 'class="muted"')
    return f'<div class="recommendations">{number}{title}{caption}{dots}</div>'


stats_content = f'''<div class="stat-hero stats-summary section-content"><div class="stats-support">{prose("p", HOME["support_value"], 'class="big-number range" data-countup')}{prose("h3", HOME["support_title"], 'class="callout-title"')}</div>{surveys}
<article class="policy-priority stats-policy">{prose("h3", HOME["policy_title"], 'class="callout-title"')}{prose("p", HOME["policy_caption"], 'class="caption"')}</article>{recommendation_card()}</div>'''


def why_photo(block):
    photo = block.get("photo")
    if not photo:
        return ""
    note = prose("span", photo["note"], 'class="why-photo-note"') if photo.get("note") else ""
    caption = f'<figcaption>{prose("span", photo["caption"])}{note}</figcaption>'
    return f'<figure class="why-photo"><img src="{h(photo["src"])}" width="{photo["width"]}" height="{photo["height"]}" alt="{h(photo["caption"])}" loading="lazy" decoding="async">{caption}</figure>'


def highlighted_why_paragraph(value, phrase):
    rendered = prose("p", value)
    if phrase and phrase in value:
        text = h(phrase)
        return rendered.replace(text, f'<span class="reading-highlight reading-highlight--yellow reading-highlight--straight">{text}</span>', 1)
    return rendered


why_sections = ""
for index, block in enumerate(COPY["why"]):
    phrase = block.get("highlight", "")
    highlight_attr = f' data-body-highlight="{h(phrase)}"' if phrase else ""
    title = prose("h2", block["title"], f'class="section-title" id="{block["id"]}-title"')
    body = f'<div class="reading">{paragraphs(block["paragraphs"])}</div>'
    if index == 0:
        citizen_paragraphs = emphasised_paragraph(block["paragraphs"][0], block["emphasis"]) + paragraphs(block["paragraphs"][1:])
        body = f'<div class="why-layout"><div class="why-heading">{title}{why_surveys}</div><div class="why-content reading">{citizen_paragraphs}</div></div>'
    elif index == 1:
        callout_body = prose("p", block["callout"]["body"])
        body_link = block["callout"]["body_link"]
        callout_body = callout_body.replace(h(body_link["text"]), f'<a href="{h(body_link["url"])}" {EXT}>{h(body_link["text"])}</a>', 1)
        callout = f'<div class="callout purple visual">{prose("strong", block["callout"]["title"])}{callout_body}</div>'
        body = f'''<div class="why-layout"><div class="why-heading">{title}</div>
<div class="why-content reading">{highlighted_why_paragraph(block["paragraphs"][0], phrase)}{callout}{prose("p", block["paragraphs"][1])}<p><a class="text-link" href="qna.html#q1">{prose("span", block["question_link"])}</a></p></div></div>'''
    elif index == 2:
        closing = COPY["why_closing"]
        emphasis = h(block["emphasis"])
        global_paragraphs = highlighted_why_paragraph(block["paragraphs"][0], phrase).replace(emphasis, f'<strong>{emphasis}</strong>', 1) + paragraphs(block["paragraphs"][1:])
        body = f'''<div class="why-layout"><div class="why-heading">{title}{recommendation_card(False)}</div>
<div class="why-content reading">{global_paragraphs}</div></div>
<div class="callout section-content why-closing">{prose("p", closing["title"], 'class="callout-title"')}{prose("p", closing["body"])}</div>'''
    else:
        body = title + body
    photo = why_photo(block)
    if index == 2:
        body = body.replace('<div class="callout section-content why-closing">', photo + '<div class="callout section-content why-closing">')
    else:
        body += photo
    why_sections += f'<section class="section{" soft" if index == 1 else ""}" id="{block["id"]}" aria-labelledby="{block["id"]}-title"{highlight_attr}><div class="wrap">{body}</div></section>'
why_body = page_hero("why.html", toc=[(b["id"], b["label"]) for b in COPY["why"]]) + why_sections


def qa_item(index, question, preview=True):
    answer = question["answer"]
    count = 2 if re.match(r"^(아니요|맞아요)[.!?。](?:\s|$)", answer) else 1
    endings = list(re.finditer(r"[.!?。](?=\s|$)", answer))
    cutoff = endings[min(count, len(endings)) - 1].end() if endings else len(answer)
    preview_text = answer[:cutoff]
    detail_text = answer[cutoff:].lstrip() if preview else answer
    summary = prose("span", preview_text, 'class="q-preview"') if preview else ""
    if not preview:
        detail = f'{prose("p", preview_text)}<a class="text-link" href="qna.html#q{index}">더 자세한 답변보기 <span aria-hidden="true">→</span></a>'
    else:
        detail = f'<p class="detail-label">자세한 답변</p>{prose("p", detail_text)}'
    return f'''<details class="qa" id="q{index}">
  <summary><span class="q-number" aria-hidden="true">Q{index}</span><span class="q-copy">{prose("span", question["question"], 'class="q-title"')}{summary}</span><span class="q-toggle" aria-hidden="true"></span></summary>
  <div class="q-detail">{detail}</div>
</details>'''


question_list = "".join(qa_item(index, question) for index, question in enumerate(COPY["questions"], 1))
home_questions = "".join(qa_item(index, question, preview=False) for index, question in enumerate(COPY["questions"][:5], 1))
qna_body = page_hero("qna.html") + f'''<section class="section"><div class="wrap">
  <div class="faq-toolbar" hidden><div class="field"><label for="faq-search">질문 검색</label><input type="search" id="faq-search" placeholder="질문을 입력하세요" aria-controls="faq-list" aria-describedby="faq-count"></div><button class="btn small" type="button" id="faq-expand" aria-controls="faq-list" aria-expanded="false">모두 펼치기 <span aria-hidden="true">+</span></button></div>
  <p class="faq-count" id="faq-count" role="status" aria-live="polite">질문 {len(COPY["questions"])}개</p>
  <div id="faq-list">{question_list}</div><p class="empty" id="faq-empty" hidden>검색 결과 없음</p>
</div></section>'''

periods = ""
for index, period in enumerate(COPY["timeline"], 1):
    items = ""
    for item in period["items"]:
        meta = item.get("meta", {})
        metadata = "".join(prose("span", value.strip(), f'class="timeline-{key}"') for key in ("date", "actor", "kind") if meta.get(key) for value in (meta[key].split("/") if key == "kind" else [meta[key]]))
        prefix = f'{meta.get("actor", "")}({meta.get("date", "")}) - '
        title = item["title"].removeprefix(prefix) if meta.get("actor") and meta.get("date") else item["title"]
        items += f'<li class="timeline-item"><article class="timeline-card"><div class="timeline-meta">{metadata}</div>{prose("h3", title)}{linked_paragraphs(item)}</article></li>'
    years = prose("span", period["years"], 'class="years"') if period.get("years") else ""
    periods += f'<section class="period" id="{period["id"]}" aria-labelledby="{period["id"]}-title"><div class="period-head"><span class="period-number" aria-hidden="true">{index:02d}</span>{prose("h2", period["title"], f'id="{period["id"]}-title"')}{years}</div><ol class="timeline">{items}</ol></section>'
timeline_body = page_hero("timeline.html")
timeline_body += f'<section class="section"><div class="wrap"><div class="timeline-periods" data-timeline>{periods}</div></div></section>'

def resource_button(item):
    return f'<a class="text-link" href="{h(item["url"])}" {EXT}>자료 보기 <span aria-hidden="true">↗</span></a>'


resource_thumbnails = json.loads((ROOT / "content/resource-thumbnails.json").read_text(encoding="utf-8"))


def resource_card(item):
    thumb = resource_thumbnails.get(item["url"])
    title = prose("h2", item["title"])
    opening = re.search(r"[<〈《「『]", item["title"])
    if opening and opening.start() > 0:
        at = opening.start()
        title = f'<h2 data-manuscript><span class="resource-title-line">{h(item["title"][:at])}</span><span class="resource-title-line">{h(item["title"][at:])}</span></h2>'
    image = f'<a class="resource-thumbnail" href="{h(item["url"])}" {EXT} aria-label="{h(item["title"])}"><img src="{h(thumb["src"])}" width="{thumb["width"]}" height="{thumb["height"]}" alt="{h(item["title"])}" loading="lazy" decoding="async"></a>' if thumb else ""
    return f'<li class="resource{" resource--illustrated" if thumb else ""}">{image}<div class="resource-content">{title}{prose("p", item["by"], "class=\"by\"")}{paragraphs(item["paragraphs"])}{resource_button(item)}</div></li>'


resource_items = "".join(resource_card(item) for item in COPY["resources"])
resources_body = page_hero("resources.html")
resources_body += f'''<section class="section" id="library"><div class="wrap"><ul class="resource-list" data-doc-resources>{resource_items}</ul></div></section>
<section class="section soft" id="info" aria-labelledby="info-title"><div class="wrap">{prose("h2", "정보", 'class="section-title" id="info-title"')}
<table class="info-table"><tbody>
  <tr data-site-credit><th scope="row">제작</th><td>{prose("span", "차별금지법제정연대")}, <a class="credit-link" href="https://www.instagram.com/dotori_labs/" {EXT}>{prose("span", COPY["site_credits"]["production"])}</a></td></tr>
  <tr data-site-credit><th scope="row">{COPY["site_credits"]["illustration_label"]}</th><td><a class="credit-link" href="https://www.instagram.com/hamsoosee_note/" {EXT}>{prose("span", COPY["site_credits"]["illustration"])}</a></td></tr>
  <tr><th scope="row">홈페이지</th><td><div class="info-links">{external(LINKS["home"], "equalityact.kr", "info-link")}</div></td></tr>
  <tr><th scope="row">후원 계좌</th><td><div class="info-links">{external(LINKS["donate"], "후원하기", "info-link")}{prose("span", "우리은행 1006‒201‒507617 차별금지법제정연대")}</div></td></tr>
  <tr><th scope="row">SNS</th><td><div class="info-social">{"".join(f'<a href="{h(LINKS[key])}" aria-label="{label}" {EXT}><span class="social-icon social-icon--{key}" aria-hidden="true"></span></a>' for key, label in (("facebook", "페이스북"), ("instagram", "인스타그램"), ("twitter", "X")))}</div></td></tr>
  <tr><th scope="row">이메일</th><td>{prose("span", "equalact2017@gmail.com")}</td></tr>
  <tr><th scope="row">뉴스레터</th><td><div class="info-links">{external(LINKS["newsletter"], "구독하기", "info-link")}</div></td></tr>
</tbody></table></div></section>'''

pillars = "".join(f'<article class="pillar"><div class="role" aria-hidden="true">{index:02d}</div>{prose("h3", title)}{prose("p", body)}</article>' for index, (title, body) in enumerate(HOME["pillars"], 1))
def home_scene_card(scene, index):
    artwork = SCENE_ILLUSTRATIONS.get(scene["id"])
    classes = "scene-card scene-card--illustrated" if artwork else "scene-card"
    glyph = "" if artwork else f'<span class="scene-glyph" aria-hidden="true">{["[ ]", "?", "↔", "="][(index - 1) % 4]}</span>'
    image = scene_image(artwork, "scene-card-illustration")
    return f'<a class="{classes}" href="scenes.html#{scene["id"]}"><div class="scene-top"><span class="scene-index" aria-hidden="true">{index:02d}</span>{glyph}</div>{prose("h3", scene["title"])}{image}</a>'


scene_cards = "".join(home_scene_card(scene, index) for index, scene in enumerate(COPY["scenes"], 1))
if " ".join(HOME["slogan_lines"]) != HOME["slogan"]:
    raise ValueError("Hero line breaks must preserve the approved slogan")
slogan_lines = " ".join(
    f'<span class="hero-title-line">{wavy_emphasis(line, tag="mark") if index == len(HOME["slogan_lines"]) - 1 else h(line)}</span>'
    for index, line in enumerate(HOME["slogan_lines"])
)
def home_event_title(item):
    meta = item.get("meta", {})
    prefix = f'{meta.get("actor", "")}({meta.get("date", "")}) - '
    return item["title"].removeprefix(prefix) if meta.get("actor") and meta.get("date") else item["title"]


home_timeline = "".join(
    f'<li class="home-timeline-step"><a href="timeline.html#{period["id"]}">{prose("span", period.get("years", ""), 'class="home-timeline-years"')}{prose("h3", period["title"])}<ul>{"".join("<li>" + prose("h4", line) + "</li>" for item in period["items"] for line in home_event_title(item).splitlines())}</ul></a></li>'
    for period in COPY["timeline"]
)
index_body = f'''<section class="hero" aria-labelledby="hero-title"><div class="wrap">
  <h1 id="hero-title" data-manuscript>{slogan_lines}</h1>
  {prose("p", HOME["description"], 'class="hero-lead"')}
</div>
<a class="hero-scroll" href="#summary-title" aria-label="다음 섹션으로 이동"><svg viewBox="0 0 48 64" aria-hidden="true" focusable="false"><path d="M24 4v52M7 39l17 17 17-17"/></svg></a></section>
<section class="section" aria-labelledby="summary-title"><div class="wrap">{prose("h2", HOME["summary_title"], 'class="section-title" id="summary-title"')}<div class="pillars">{pillars}</div><div class="section-foot summary-more">{prose("p", HOME["summary_note"], 'class="caption"')}<a class="btn purple" href="about.html">더 알아보기 <span class="arrow" aria-hidden="true">→</span></a></div></div></section>
<section class="section home-scenes" aria-labelledby="scenes-title"><div class="wrap">{prose("h2", PAGES[1][2], 'class="section-title" id="scenes-title"')}<div class="scene-grid">{scene_cards}</div></div></section>
<section class="section" aria-labelledby="stats-title"><div class="wrap">{prose("h2", HOME["stats_title"], 'class="section-title" id="stats-title"')}
{stats_content}
<div class="section-foot"><a class="text-link" href="why.html">{prose("span", HOME["stats_link_label"])} <span aria-hidden="true">→</span></a></div></div></section>
<section class="section soft" aria-labelledby="qa-title"><div class="wrap">{prose("h2", HOME["questions_title"], 'class="section-title" id="qa-title"')}<div class="qa-list-simple section-content">{home_questions}</div><div class="section-foot"><a class="text-link" href="qna.html">{prose("span", HOME["questions_link_label"])} <span aria-hidden="true">→</span></a></div></div></section>
<section class="section home-timeline-section" aria-labelledby="home-timeline-title"><div class="wrap">{prose("h2", "타임라인", 'class="section-title" id="home-timeline-title"')}<div class="home-timeline-stage section-content"><div class="home-timeline-tools" data-home-timeline-tools hidden>{prose("p", HOME["timeline_scroll_hint"], 'class="caption"')}<button class="btn small" type="button" data-timeline-prev aria-label="타임라인 이전 내용 보기">←</button><button class="btn small" type="button" data-timeline-next aria-label="타임라인 다음 내용 보기">→</button></div><div class="home-timeline-scroll" tabindex="0" role="region" aria-label="수평 타임라인"><ol class="home-timeline" data-home-timeline>{home_timeline}</ol></div></div><div class="section-foot"><a class="text-link" href="timeline.html">{prose("span", HOME["timeline_link_label"])} <span aria-hidden="true">→</span></a></div></div></section>
<section class="section pink-soft" id="join" aria-labelledby="join-title"><div class="wrap">{prose("h2", HOME["join_title"], 'class="section-title" id="join-title"')}<div class="join">
<article class="join-path">{prose("p", HOME["share_question"], 'class="join-question"')}{prose("p", HOME["share"])}<div class="actions"><button class="btn small" type="button" data-share hidden>페이지 공유하기</button>{external(LINKS["leaflet"], HOME["leaflet"], "btn pink small")}</div></article>
<article class="join-path">{prose("p", HOME["newsletter_question"], 'class="join-question"')}{prose("p", HOME["newsletter"])}<div class="actions">{external(LINKS["newsletter"], HOME["newsletter_button"], "btn purple small")}</div></article>
<article class="join-path">{prose("p", HOME["donate"], 'class="join-question"')}{prose("p", HOME["donate_description"])}<div class="actions">{external(LINKS["donate"], "후원하기", "btn yellow small")}</div></article>
</div></div></section>'''

PAGE_LINK = re.compile(r'href="(index|' + "|".join(name[:-5] for name, *_ in PAGES) + r')\.html(#[^"]*)?"')


def clean_urls(html):
    html = PAGE_LINK.sub(lambda match: f'href="{"/" if match[1] == "index" else "/" + match[1]}{match[2] or ""}"', html)
    return html.replace('href="assets/', 'href="/assets/').replace('src="assets/', 'src="/assets/')


bodies = [about_body, scenes_body, why_body, qna_body, timeline_body, resources_body]
pages = [("index.html", HOME["name"], HOME["description"], index_body)]
pages += [(name, title, title, body) for (name, _, _, title), body in zip(PAGES, bodies)]
for filename, title, description, body in pages:
    (OUT / filename).write_text(clean_urls(layout(filename, title, description, body)), encoding="utf-8")
    print("wrote", filename)
