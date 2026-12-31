#!/usr/bin/env python3
"""Deterministic site builder for drunken-goddess-reflux.com (SOP v3.22–v3.28).

Builds the F9 homepage, all guide/database/ending/character pages, trust pages, and 404.html
from structured data + data/drunken-goddess-reflux-pages.json, then runs register_page.py
to sync navigation, breadcrumbs, related tasks, unified footer, and sitemap.
"""
import html
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = ROOT / "data" / "drunken-goddess-reflux-pages.json"
INTEGRATIONS_PATH = ROOT / "config" / "integrations.json"
CSS_VER = "20261210c"
SITE = "https://drunken-goddess-reflux.com"
STEAM_URL = "https://store.steampowered.com/app/4150720/Drunken_Goddess_Reflux/"
UPDATED = "2026-12-10"
PATCH_URL = "https://store.steampowered.com/news/app/4150720/view/699909759597281885"


def analytics_tags() -> str:
    if not INTEGRATIONS_PATH.exists():
        return ""
    cfg = json.loads(INTEGRATIONS_PATH.read_text(encoding="utf-8"))
    out = []
    for item in cfg.get("integrations", []):
        if item.get("type") == "analytics" and item.get("src") and item.get("website_id"):
            out.append(f'<script defer src="{e(item["src"])}" data-website-id="{e(item["website_id"])}"></script>')
    return "\n".join(out)


def body_end_tags() -> str:
    if not INTEGRATIONS_PATH.exists():
        return ""
    cfg = json.loads(INTEGRATIONS_PATH.read_text(encoding="utf-8"))
    out = []
    for item in cfg.get("integrations", []):
        if item.get("type") == "ad" and item.get("position") == "body_end" and item.get("src"):
            cfasync = ' data-cfasync="false"' if item.get("cfasync") is False else ""
            out.append(f'<script{cfasync} src="{e(item["src"])}"></script>')
    return "\n".join(out)


def e(text: str) -> str:
    return html.escape(text, quote=True)


def head_html(title: str, desc: str, canonical: str, extra_css=(), extra_head="", noindex=False) -> str:
    robots = '<meta name="robots" content="noindex,follow">\n' if noindex else ""
    links = [f'<link rel="stylesheet" href="/assets/theme.css?v={CSS_VER}">']
    for c in extra_css:
        links.append(f'<link rel="stylesheet" href="{c}?v={CSS_VER}">')
    css_block = "\n".join(links)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
{robots}<link rel="canonical" href="{e(canonical)}">
<meta name="theme-color" content="#100812">
<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/favicon.ico" sizes="16x16 32x32 48x48">
<link rel="icon" type="image/png" sizes="32x32" href="/assets/favicon-32.png">
<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">
{css_block}
{analytics_tags()}
{extra_head}</head>"""


def header_html() -> str:
    return """<header class="site-head">
<div class="wrap head-inner">
<a class="brand" href="/"><img src="/assets/logo-256.png" width="32" height="32" alt="" class="logo"><span class="brand-text"><span class="brand-title">Drunken Goddess Reflux</span><span class="brand-sub">Pandemonium Bar Notes</span></span></a>
<nav class="desktop-nav" aria-label="Primary"></nav>
<details class="mobile-menu">
<summary aria-label="Toggle navigation menu">Menu</summary>
<nav class="mobile-links" aria-label="Mobile navigation"></nav>
</details>
</div>
</header>"""


def page_shell(title: str, desc: str, rel_url: str, body_cls: str, data_format: str, main_html: str,
               extra_css=(), extra_head="", noindex=False, extra_script="", include_ads: bool = True) -> str:
    canonical = SITE + rel_url
    preview = re.search(r'<img src="(/assets/frames/[^"]+)"', main_html)
    if preview and not noindex:
        extra_head += f'<meta property="og:image" content="{SITE}{e(preview.group(1))}">\n'

    fmt_attr = f' data-format="{data_format}"' if data_format else ""
    extra = extra_script if (not extra_script or extra_script.endswith("\n")) else extra_script + "\n"
    body_ads = body_end_tags() if include_ads else ""
    if body_ads:
        body_ads += "\n"
    return (
        head_html(title, desc, canonical, extra_css=extra_css, extra_head=extra_head, noindex=noindex)
        + f'\n<body class="{body_cls}"{fmt_attr}>\n'
        + header_html()
        + f"\n<main>\n{main_html}\n</main>\n"
        + '<footer class="site-footer"></footer>\n'
        + extra
        + body_ads
        + "</body>\n</html>\n"
    )


def fig_html(src: str, width: int, height: int, alt: str, caption: str = "", eager: bool = False) -> str:
    loading = "eager" if eager else "lazy"
    cap = f"<figcaption>{e(caption)}</figcaption>" if caption else ""
    return f'<figure class="guide-fig"><img src="{src}" width="{width}" height="{height}" loading="{loading}" alt="{e(alt)}">{cap}</figure>'


def write_page(rel_path: str, content: str) -> None:
    p = ROOT / rel_path
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists() and p.read_text(encoding="utf-8") == content:
        return
    p.write_text(content, encoding="utf-8", newline="\n")


STEAM = json.loads((ROOT / "data/steam-platforms.json").read_text(encoding="utf8"))
MAC = STEAM["platforms"]["mac"]
LINUX = STEAM["platforms"]["linux"]
OS_LIST = ", ".join(name for name, enabled in (("Windows", True), ("macOS", MAC), ("Linux", LINUX)) if enabled)
DECK_RATING = {3: "Verified"}[STEAM["deck"]]
LANGUAGE_COUNT = len(STEAM["languages"])


def build_homepage(m: dict) -> str:
    m = dict(m, faq=[dict(row) for row in m["faq"]])
    for item in m["faq"]:
        item["a"] = item["a"].replace("{deck}", DECK_RATING).replace("{native}", "native Mac, ")
        if item["href"] == "/platforms/" and (MAC or LINUX):
            item["a"] = (f"Steam lists {OS_LIST}. The Steam Deck rating is {DECK_RATING}. "
                         "No official mobile, PS5 or Switch port is listed. The public Steam demo was canceled.")
    cards_li = []
    for i, c in enumerate(m["cards"]):
        loading = "eager" if i < 2 else "lazy"
        cards_li.append(
            f'<li><a class="dgr-card" href="{e(c["href"])}">'
            f'<img src="{e(c["img"])}" width="600" height="338" loading="{loading}" alt="{e(c["alt"])}">'
            f'<span class="dgr-card-body"><strong>{e(c["label"])}</strong>'
            f'<span class="dgr-card-text">{e(c["blurb"])}</span></span></a></li>'
        )
    updates_li = [
        f'<li><time datetime="{e(u["date"])}">{e(u["date"])}</time>'
        f'<span>{e(u["text"])} <a href="{e(u["href"])}">{e(u["label"])} →</a></span></li>'
        for u in m["updates"]
    ]
    groups_html = []
    for g in m["groups"]:
        items = "".join(
            f'<li><a href="{e(href)}">{e(title)}<span>{e(desc)}</span></a></li>'
            for href, title, desc in g["items"]
        )
        groups_html.append(
            f'<div class="dgr-group"><h3>{e(g["label"])}</h3><p>{e(g["text"])}</p><ul>{items}</ul></div>'
        )
    faq_html = []
    faq_ld_items = []
    for f in m["faq"]:
        faq_html.append(
            f'<details><summary>{e(f["q"])}</summary>'
            f'<p>{e(f["a"])}</p></details>'
        )
        faq_ld_items.append({
            "@type": "Question",
            "name": f["q"],
            "acceptedAnswer": {"@type": "Answer", "text": f["a"]},
        })

    faq_ld = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": faq_ld_items,
    }
    extra_head = '<script type="application/ld+json">' + json.dumps(faq_ld, ensure_ascii=False) + "</script>\n"

    main = f"""<div class="wrap">
<section class="dgr-hero" aria-label="Introduction">
<p class="dgr-kicker">Unofficial bar handbook</p>
<h1>Drunken Goddess Reflux Guide</h1>
<p class="dgr-deck">Stuck at Femme's stool with the keys, or chasing the Goddess Fragment true ending? Jump straight to the route, card table, or ending trigger you need.</p>
<ul class="dgr-status" aria-label="Game status">
<li>Steam PC · Ver. 1.0.2</li>
<li>$4.99</li>
<li>Released 2026-12-08</li>
<li>11 Endings · 12 Cards · 15 Rules · Calculator</li>
<li class="live">Updated 2026-12-28</li>
</ul>
<div class="dgr-actions">
<a class="btn" href="/how-to-use-keys/">Keys &amp; door guide</a>
<a class="btn btn-ghost" href="/endings/">All 11 endings</a>
</div>
</section>

<div class="dgr-fold-preview" aria-label="Endings and true route summary">
<div class="dgr-fold-badges">
<span class="badge b-true">1 True</span>
<span class="badge b-happy">1 True?</span>
<span class="badge b-happy">2 Happy</span>
<span class="badge b-bad">7 Bad</span>
</div>
<div class="dgr-fold-route"><strong>True End</strong>Lv3+ Overkill → Femme's room → <a href="/characters/sin-souls/">Lustful Soul I</a> (Asmoretto) → Win w/ <a href="/cards/">Pukey Kiss</a> → Lv4 <em>Close Hell</em></div>
</div>

<section id="guides">
<h2 class="dgr-sec">Pick a bar guide</h2>
<ul class="dgr-cards">{"".join(cards_li)}</ul>
</section>

<section id="endings-glance">
<h2 class="dgr-sec">11 endings at a glance</h2>
<div class="dgr-route-strip">
<strong>True End Path</strong>
<span>Silver &amp; Golden Keys → Lv3+ Overkill to enter Femme's room → Buy <a href="/characters/sin-souls/">Lustful Soul I</a> (Asmoretto) → Win with <a href="/cards/">Pukey Kiss</a> → Clear Level 4 &amp; pick <em>Close Hell</em></span>
</div>
<div class="dgr-glance">
<div class="dgr-panel">
<div class="dgr-panel-head"><h3>True &amp; Door True?</h3><span class="badge b-true">1 True · 1 True?</span></div>
<ul>
<li><a href="/endings/goddess-regained/">Goddess Regained</a> (True) — Close Hell with Goddess Fragment</li>
<li><a href="/endings/riveder-le-stelle/">Riveder le Stelle</a> ("True End?") — Open door before 3 Cursed Souls</li>
</ul>
</div>
<div class="dgr-panel">
<div class="dgr-panel-head"><h3>Happy Endings</h3><span class="badge b-happy">2 Happy</span></div>
<ul>
<li><a href="/endings/paradise-lost/">Paradise Lost</a> — Pick Keep Toasting in Level 4</li>
<li><a href="/endings/a-toast-to-hell/">A Toast to Hell</a> — Clear 99 Showdowns in Hell</li>
</ul>
</div>
<div class="dgr-panel">
<div class="dgr-panel-head"><h3>Bad Endings</h3><span class="badge b-bad">7 Bad</span></div>
<ul>
<li><a href="/endings/perdition/">Perdition</a> · <a href="/endings/lussuria/">Lussuria</a></li>
<li><a href="/endings/cocytus/">Cocytus</a> · <a href="/endings/darling-died/">Darling Died</a></li>
<li><a href="/endings/self-pollution/">Self-Pollution</a> · <a href="/endings/pandoras-box/">Pandora's Box</a></li>
<li><a href="/endings/behold-hell-is-within-you/">Behold, Hell Is Within You</a></li>
</ul>
</div>
</div>
</section>

<section id="updates">
<h2 class="dgr-sec">Latest updates</h2>
<ul class="dgr-updates">{"".join(updates_li)}</ul>
</section>

<section id="all-guides">
<h2 class="dgr-sec">All guides by task</h2>
<div class="dgr-groups">{"".join(groups_html)}</div>
</section>

<section id="about-game">
<h2 class="dgr-sec">About Pandemonium</h2>
<div class="dgr-summary">
<p><strong>Drunken Goddess Reflux</strong> (WHO YOU / Alliance Arts) is a shot-glass roulette and deception card game set inside Pandemonium, Hell's bar. Each showdown pits you against demon bartender <strong>Femme Soule</strong>: track alcohol proofs, play cards unlocked by Sin Souls, and get her to her limit while staying below yours.</p>
</div>
</section>

<section id="faq">
<h2 class="dgr-sec">Common questions</h2>
<div class="dgr-faq">{"".join(faq_html)}</div>
</section>
</div>"""

    return page_shell(
        title="Drunken Goddess Reflux Guide: Keys, Cards & All 11 Endings",
        desc="Unofficial guide to Drunken Goddess Reflux (Ver. 1.0.1): keys, all 11 endings, 12 cards, 12 drinks, 35 achievements and the true ending route.",
        rel_url="/",
        body_cls="dgr-theme dgr-hub",
        data_format="hub",
        main_html=main,
        extra_css=("/assets/hub.css",),
        extra_head=extra_head,
    )


def build_keys_page() -> str:
    main = f"""<article class="prose">
<header class="article-head">
<h1>How to Use the Keys in Drunken Goddess Reflux</h1>
<p class="meta-line"><span>Drunken Goddess Reflux Guide · Updated 2026-12-17 · Ver. 1.0.1</span><span class="badge b-green">Progression</span></p>
<div class="answer-box"><p><strong>Win three rounds in Level 3, then sit at Femme’s stool.</strong> Choose <strong>I want to open the door</strong> to spend the Silver and Golden Keys. The dialogue uses both keys for you. There is no need to click the stands.</p>
<p>Want Level 4? Stay away from the door option. Get the <a href="/goddess-fragment-true-ending/">Goddess Fragment</a> and choose <strong>I want to close Hell</strong> instead. <a href="#stool-choices">4-way stool table</a> · <a href="#third-key">Where is the third key?</a></p></div>
</header>
<h2>How to get and pick up the Silver and Golden keys</h2>
<ol>
<li><strong>Silver key:</strong> Win three rounds on Level 1. If it does not enter your pocket automatically, interact with the wall mirror after the third win to swallow/claim it.</li>
<li><strong>Golden key:</strong> Win three rounds on Level 2, then check the wall mirror if it does not auto-collect.</li>
</ol>
<h2 id="stuck">Both keys are visible. Why can’t I use them?</h2>
<p>Femme swallows both keys when you enter Level 3. Keep playing through Level 3 showdowns — she returns the Silver and Golden keys after your third win in Level 3.</p>
<p>Check the <strong>Round</strong> label. Turn 4 of Round 1 still counts as the first round. A draw repeats the round. Once you win Round 3, return to the stool and talk to Femme.</p>
{fig_html("/assets/frames/keys-at-stool.webp",960,540,"Silver and Golden Keys on the left side of the counter opposite Femme","Both keys are visible on the left. Talk to Femme from the stool to pick the door route.",eager=False)}
<h2 id="choice">Open the door or keep going to Level 4?</h2>
<ul>
<li><strong>Open the door with &lt;3 Cursed Souls:</strong> Triggers <a href="/endings/riveder-le-stelle/">Riveder le Stelle</a> ("True End?").</li>
<li><strong>Open the door with all 3 Cursed Souls:</strong> Triggers the bad ending <a href="/endings/cocytus/">Cocytus</a> (see <a href="/characters/cursed-souls/">Cursed Souls</a>).</li>
<li><strong>Keep going for Level 4 (third key / Goddess Fragment):</strong> Before choosing a route, check that you have the fragment. Unlock Asmoretto via <a href="/characters/sin-souls/">Lustful Soul I</a>, win a match after using <a href="/cards/">Pukey Kiss</a> to obtain the Goddess Fragment, then choose <strong>I want to close Hell</strong> and <strong>Swallow the pain of reality</strong> at the stool. See the <a href="/goddess-fragment-true-ending/">Level 4 route</a> for the final glass.</li>
</ul>
<h2 id="stool-choices">Level 3 stool decision matrix</h2>
<p>Once Femme returns both keys after Level 3 Round 3, your stool dialogue locks in one of four outcomes:</p>
<div class="scroll"><table>
<thead><tr><th>Stool Dialogue Choice</th><th>Required Condition</th><th>Outcome</th></tr></thead>
<tbody>
<tr><td><strong>I want to open the door</strong></td><td>Silver + Golden Keys, 0–2 Cursed Souls</td><td><a href="/endings/riveder-le-stelle/">Riveder le Stelle</a> ("True End?")</td></tr>
<tr><td><strong>I want to open the door</strong></td><td>Silver + Golden Keys, all 3 Cursed Souls</td><td><a href="/endings/cocytus/">Cocytus</a> (Bad End · <em>I'm In</em>)</td></tr>
<tr><td><strong>I want to close Hell</strong> (or pick <em>Fear</em>)</td><td>Missing Goddess Fragment, or choose <em>Fear the pain of reality</em></td><td><a href="/endings/behold-hell-is-within-you/">Behold, Hell Is Within You</a> (Bad End)</td></tr>
<tr><td><strong>I want to close Hell</strong> → <em>Swallow the pain</em></td><td>Silver + Golden Keys + <strong>Goddess Fragment</strong></td><td>Opens <strong>Level 4</strong> → <a href="/endings/goddess-regained/">Goddess Regained</a> or <a href="/endings/paradise-lost/">Paradise Lost</a></td></tr>
</tbody></table></div>
<h2 id="third-key">Where is the third key?</h2>
<p>There is no third metal key on the counter or in the wall mirror. The "third key" referenced in the bar notes is the <a href="/goddess-fragment-true-ending/">Goddess Fragment</a>:</p>
<ol>
<li>Win a Level 3+ showdown by <strong>Overkill (+10 over Femme's cap)</strong> and enter Femme's private room once (use the <a href="/strategy/#calculator">Overkill calculator</a> to hit the exact target).</li>
<li>Buy <strong>Lustful Soul I</strong> (50 coins) during exploration to add <a href="/drinks/#asmoretto">Asmoretto</a> to the bar menu.</li>
<li>Drink Asmoretto during a match, play <strong>Pukey Kiss</strong>, and win that showdown. The fragment stays active automatically for the stool prompt.</li>
</ol>
{fig_html("/assets/frames/final-choice-hell.webp", 959, 540, "Level 4 shot glass decision showing Close Hell and Keep Toasting after clearing the third-key route", "Choosing I want to close Hell with the Goddess Fragment opens Level 4 and the final two-glass choice.", eager=False)}
</article>"""
    return page_shell(
        title="How to Use the Keys in Drunken Goddess Reflux",
        desc="Get both keys back after Level 3 in Drunken Goddess Reflux. Compare the door endings with the Goddess Fragment choice that opens Level 4.",
        rel_url="/how-to-use-keys/",
        body_cls="dgr-theme dgr-guide",
        data_format="other",
        main_html=main,
    )


def build_true_ending_page() -> str:
    main = f"""<article class="prose">
<header class="article-head">
<h1>Goddess Fragment and the True Ending</h1>
<p class="meta-line"><span>Drunken Goddess Reflux Guide · Updated 2026-12-21 · Ver. 1.0.2</span><span class="badge b-true">True End Route</span></p>
<div class="answer-box"><p><strong>The third key is the Goddess Fragment.</strong> Visit Femme’s room, spend 50 coins on Lustful Soul I, drink Asmoretto, then play Pukey Kiss and win that showdown. The fragment stays active automatically—spend it through Femme’s Level 3 stool dialogue to open Level 4.</p><p><a href="#use-fragment">How to use the fragment</a> · <a href="#level-four">Level 4 dialogue</a> · <a href="#final-choice">Close Hell vs Keep Toasting</a></p></div>
</header>
<h2>Step 1: Enter Femme's room, unlock Asmoretto &amp; Pukey Kiss</h2>
<ol>
<li>Win a showdown on <strong>Level 3 or higher by Overkill</strong> (pushing Femme 10+ points over her max intoxication) to trigger the One-Night event and wake up in Femme's private room.</li>
<li>After visiting her room, buy <strong>Lustful Soul I</strong> for 50 coins during bar exploration (see the <a href="/characters/sin-souls/">Sin Souls &amp; drinks table</a>).</li>
<li>Unlocking Lustful Soul I adds <strong>Asmoretto (1 ABV)</strong> to the drink pool. Drink Asmoretto during a match to draw the <a href="/cards/">Pukey Kiss</a> card, which redirects that turn's incoming intoxication onto Femme.</li>
</ol>
{fig_html("/assets/frames/overkill-bonus.webp", 959, 540, "In-game Overkill Bonus banner with Femme at 121/78 intoxication and red candles burning on the right", "An Overkill win on Level 3+ opens Femme's room and unlocks Lustful Soul I in exploration.")}
<h2>Step 2: Trigger the Goddess Fragment</h2>
<p>Use <strong>Pukey Kiss</strong> at least once in a match where you drink Asmoretto and win that showdown. Check for the fragment before you choose a route at the stool.</p>
<h3>Still missing the fragment?</h3>
<ul>
<li><strong>No Lustful Soul I:</strong> Check whether you actually entered the room after the Overkill. One visit is enough. The <a href="/endings/lussuria/">third visit ends the run</a>.</li>
<li><strong>No Asmoretto:</strong> Buying the soul adds a drink to the pool. Check the bottle name before the shuffle. Other 1 ABV drinks give different cards.</li>
<li><strong>Pukey Kiss is grey:</strong> Check the card’s <a href="/cards/#card-level">Required Intoxication</a>. Play it before choosing a glass and make sure you win the showdown.</li>
</ul>
<h2 id="use-fragment">How to use the Goddess Fragment</h2>
<p>There is no inventory screen or manual button to equip or use the Goddess Fragment. Once you win a showdown after playing Pukey Kiss, the game tracks the fragment automatically for that run. You use it in two places:</p>
<ul>
<li><strong>Opening Level 4:</strong> After three wins on Level 3, sit at Femme’s bar stool with both keys and choose <strong>I want to close Hell</strong> → <strong>Swallow the pain of reality</strong>. Without the fragment, the first choice triggers <a href="/endings/behold-hell-is-within-you/">Behold, Hell Is Within You</a> instead.</li>
<li><strong>Unlocking Astaquila:</strong> Holding the fragment from Level 3 onward also lets Femme roll the <a href="/rules/">Astaquila rule</a> once her intoxication reaches at least 50% of her cap on Straight (Ver. 1.0.2 adjusted Astaquila's appearance rate on Strong difficulty).</li>
</ul>
<h2 id="level-four">Step 3: Reach Goddess Regained in Level 4</h2>
<ol>
<li>After three Level 3 wins, Femme returns both keys. With the fragment, sit at her stool and choose <strong>I want to close Hell</strong>.</li>
<li>Choose <strong>Swallow the pain of reality</strong> to start Level 4. This is the DELIRIUM achievement trigger. Win three more rounds to reach the two glasses.</li>
<li>At the final glass, select <strong>"Close Hell"</strong> and confirm with <strong>"I'm sure"</strong> to unlock <a href="/endings/goddess-regained/">Goddess Regained</a>.</li>
</ol>
<p><strong>Level 4 round caps &amp; prep:</strong> Femme's intoxication cap jumps to <strong>108 / 138 / 168</strong> across Rounds 1–3 on Straight (<strong>162 / 207 / 252</strong> on Strong), while any single glass caps at <strong>99 ABV</strong>. Enter with 200–300 coins to reroll lethal <a href="/rules/">Femme's Deception rules</a> (especially Last Call and Femme's Blessing) and use the <a href="/strategy/#round-targets">Level 4 strategy &amp; Overkill calculator</a> to plan two-shot finishes with Demon's Blessing and Bell of Confusion.</p>
{fig_html("/assets/frames/final-choice-hell.webp", 959, 540, "Level 4 final choice screen with Femme Soule and two shot glasses labeled Close Hell and Keep Toasting", "Choose Close Hell at the Level 4 final glass while holding the Goddess Fragment.", eager=False)}
<h2 id="final-choice">Close Hell vs Keep Toasting</h2>
<p>Both glasses appear after winning three rounds in Level 4. Use the comparison below to pick your order, or <a href="/beginner-guide/#save">back up your save files</a> during bar exploration before entering the final scene.</p>
<div class="scroll"><table>
<thead><tr><th>Final Glass</th><th>Ending Unlocked</th><th>Type</th><th>Post-Game Unlock</th><th>Recommended Order</th></tr></thead>
<tbody>
<tr><td><strong>Close Hell</strong> (+ "I'm sure")</td><td><a href="/endings/goddess-regained/">Goddess Regained</a></td><td><span class="badge b-true">True End</span></td><td>Story conclusion</td><td>Pick first if you want the true ending immediately</td></tr>
<tr><td><strong>Keep Toasting</strong> (+ "I'm sure")</td><td><a href="/endings/paradise-lost/">Paradise Lost</a></td><td><span class="badge b-happy">Happy End</span></td><td>Unlocks <strong>99 Showdowns in Hell</strong> on title menu</td><td>Pick first if you want to unlock Level 5 (<a href="/endings/a-toast-to-hell/">A Toast to Hell</a>) right away</td></tr>
</tbody></table></div>
<h2>Alternate final choices</h2>
<ul>
<li>Picking <strong>"Keep Toasting"</strong> at the final glass unlocks the happy ending <a href="/endings/paradise-lost/">Paradise Lost</a> and adds 99 Showdowns in Hell to the title screen.</li>
<li>At the Level 3 stool, choosing <strong>"Fear the pain of reality"</strong> or trying to close Hell without the fragment leads to <a href="/endings/behold-hell-is-within-you/">Behold, Hell Is Within You</a>.</li>
</ul>
</article>"""
    return page_shell(
        title="Goddess Fragment and True Ending in Drunken Goddess Reflux",
        desc="Get the Goddess Fragment with Pukey Kiss in Drunken Goddess Reflux, choose the Level 3 dialogue and pick the final glass for Goddess Regained.",
        rel_url="/goddess-fragment-true-ending/",
        body_cls="dgr-theme dgr-guide",
        data_format="other",
        main_html=main,
    )


def build_cards_page() -> str:
    rows = [
        ("Check", "Inspect a hidden glass", "Basic draw", "Reveal one / 30% chance of another / 60% / 90%"),
        ("Double-Fist", "Choose two glasses for yourself", "Basic draw", "Select two / 10% chance to halve ABV / 25% / 50%"),
        ("Cool Off", "Lower current and maximum intoxication", "Basic draw", "Current −8, max −3 / max −2 / max −1 / current −10, max −1"),
        ("Demon's Blessing", "Multiply one glass's ABV", "Drink Mammotreau", "×2 / ×3 / ×4 / ×5"),
        ("Bell of Confusion", "Try to make Femme drink two glasses", "Drink Belphemead", "50% / 70% / 90% / 100% success"),
        ("Breakthrough", "Break one glass and skip your own drink", "Drink Satavodka", "Break and skip / 50% chance of one Check / one Check / two Checks"),
        ("Doping", "Draw Demon's Liver based on glasses already drunk", "Drink Beelzebourbon", "Liver reduces gain by 1 / 2 / 3 / 4"),
        ("Heaven or Hell", "Flip a glass into Water or Hellspirytus", "Drink Lucifabsinthe", "Flip speed 100% / 50% / 25% / 10%"),
        ("Pukey Kiss", "Redirect this turn's incoming intoxication to Femme", "Drink Asmoretto", "Next hand empty / only 1 Check / 2 Checks / 3 Checks (relative to max)"),
        ("Resetting Shot", "Replace cards with others from the same pool", "Drink Leviavit", "Replace hand / 25% chance of Check / 50% Check / guaranteed Check"),
        ("Bad Buzz", "Increase intoxication gain per glass", "Created by Hangover", "+1 / +2 / +3 / +4"),
        ("Demon's Liver", "Reduce intoxication gain per glass", "Created by Doping", "−1 / −2 / −3 / −4"),
    ]
    tr_html = "".join(
        f'<tr><td><strong>{e(name)}</strong></td><td>{e(eff)}</td><td>{e(src)}</td><td>{e(lvl)}</td></tr>'
        for name, eff, src, lvl in rows
    )
    script = """<script>
(function(){
  var q = document.getElementById('card-search');
  var rows = Array.prototype.slice.call(document.querySelectorAll('#cards-table tbody tr'));
  var count = document.getElementById('card-count');
  if(!q || !rows.length) return;
  q.addEventListener('input', function(){
    var term = q.value.trim().toLowerCase();
    var shown = 0;
    rows.forEach(function(r){
      var ok = !term || r.textContent.toLowerCase().indexOf(term) !== -1;
      r.hidden = !ok;
      if(ok) shown++;
    });
    if(count) count.textContent = shown + ' / ' + rows.length + ' cards';
  });
})();
</script>
"""
    main = f"""<article class="prose wide">
<header class="article-head">
<h1>Cards in Drunken Goddess Reflux</h1>
<p class="meta-line"><span>Drunken Goddess Reflux Guide · Updated 2026-12-15 · Ver. 1.0.1</span><span class="badge b-green">12 Cards</span></p>
<div class="answer-box"><p><strong>Database overview:</strong> All 10 drawable showdown cards plus 2 generated cards (Bad Buzz and Demon's Liver), with unlock drinks and Level 1 to Max scaling. Upgraded a card but still seeing Lv. 1? Check <a href="#card-level">your current intoxication</a>, or jump to <a href="#combos">best cards &amp; winning combos</a>.</p></div>
</header>
<h2 style="margin-top:.3em">All 12 showdown cards</h2>
<div class="filter-bar" role="search">
<label for="card-search" class="note" style="position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0)">Filter cards</label>
<input id="card-search" class="filter-input" type="search" placeholder="Filter by card name, drink (e.g. Asmoretto) or effect..." autocomplete="off">
<span id="card-count" class="filter-count">12 / 12 cards</span>
</div>
<div class="scroll"><table id="cards-table">
<thead><tr><th>Card</th><th>Effect</th><th>How to get</th><th>Level 1 / 2 / 3 / Max</th></tr></thead>
<tbody>{tr_html}</tbody>
</table></div>
{fig_html("/assets/frames/ending-self-pollution.webp", 959, 540, "In-game showdown screen showing Femme Soule across the bar mat with the FAM vs YOU scoreboard and View Status panel", "Cards played during a showdown modify shot proofs, hand draws, or intoxication totals.")}
<h2 id="card-level">Why is my upgraded card still Level 1?</h2>
<p>Buying another copy of the same soul raises the effect you can reach. Your <strong>current intoxication</strong> decides which effect you get this turn. A low reading can leave an upgraded card at Lv. 1.</p>
<ol>
<li>Compare the first number on the YOU meter with <strong>Required Intoxication</strong> on the card. Below that number, you cannot play it.</li>
<li>Check the multiplier before using Demon’s Blessing. On a 5 ABV glass, Lv. 1 gives 10, while Max gives 25. If Femme needs 12 more, the first outcome falls short.</li>
<li>Play inspection cards first. You can use several cards before choosing a glass. Save any card marked <em>Go straight to glass selection</em> for last.</li>
</ol>
<p>Card timing and soul upgrades follow the <a href="https://steamcommunity.com/app/4150720/discussions/0/564801369037611572/">developer’s strategy guide</a>.</p>
<h2 id="cool-off">Does Cool Off permanently lower your limit?</h2>
<p>Plan around the lower cap for the rest of the run. <a href="https://gaming.stackexchange.com/questions/421940/does-cool-offs-reduced-max-intoxication-persist-after-the-round-ends">Players report</a> that it carries into the next round and resets on New Game. The exact reset point is disputed, so check the second number on your YOU meter before spending another card.</p>
<p>At <strong>14/16</strong>, a Level 1 Cool Off takes you to <strong>6/13</strong>. That leaves 7 points of room instead of 2. You gained 5 points of breathing room because the card also took 3 off your limit. If you can already take the next shot safely, save the card.</p>
<h2 id="view-hand">Check your cards before accepting Femme’s Deception</h2>
<p>After every three glasses Femme drinks, she proposes a rule from her <a href="/rules/">15 Femme’s Deception rules</a>. <strong>Double</strong> doubles both ABV and coins. If the extra ABV puts you at risk, you can spend coins to change the rule. Select <strong>View Hand</strong> before you decide. Look for Check to inspect a glass or Breakthrough to skip your drink. Since version 1.0.1, you can also pause while a Drunken Deception card is active.</p>
<h2 id="combos">Best cards and winning combos</h2>
<p>Focus coin upgrades and bottle choices around four high-impact synergies depending on whether you need fast Overkills or safe survival:</p>
<ul>
<li><strong>Demon's Blessing ×2 (Overkill &amp; 99 ABV engine):</strong> Upgrade Greedy Souls II–IV for the ×5 multiplier. Stacking two ×5 Demon's Blessing cards onto a 5 ABV glass or 9 ABV Hellspirytus hits the 99 ABV cap, clearing Level 3–4 Overkills and the <a href="/achievements/">"99" achievement</a>.</li>
<li><strong>Heaven or Hell (Water control &amp; burst):</strong> Flips any glass into Water (−3 ABV) or Hellspirytus (9 ABV). Upgrading Prideful Souls slows the flip speed down to 10%, making it the most reliable tool for healing yourself in <a href="/endings/a-toast-to-hell/">99 Showdowns in Hell</a> or generating a 9 ABV base for Demon's Blessing.</li>
<li><strong>Doping + Double-Fist (Demon's Liver loop):</strong> Doping generates one Demon's Liver card per glass you drink that turn, and each Demon's Liver lowers incoming positive ABV by 1–4. Playing Doping before Double-Fist (two glasses for you) stocks multiple Demon's Liver buffers for late-round survival.</li>
<li><strong>Check + Bell of Confusion (safe closer):</strong> Reveal hidden high-ABV glasses with Check first, then play Bell of Confusion (up to 100% success at Max) to force Femme to take two glasses at once and finish the round cleanly.</li>
</ul>
<h2>Cards that unlock endings</h2>
<ul>
<li><strong>Pukey Kiss (Asmoretto):</strong> Winning a showdown after using Pukey Kiss unlocks the Goddess Fragment needed for <a href="/goddess-fragment-true-ending/">Goddess Regained</a>.</li>
<li><strong>Cool Off (Basic draw):</strong> Playing Cool Off repeatedly until your max intoxication drops to 0 before glass selection triggers the secret bad ending <a href="/endings/self-pollution/">Self-Pollution</a>.</li>
</ul>
<h2>How to unlock drink-tied cards</h2>
<p>Seven of the cards above require unlocking their matching drink through the seven <a href="/characters/sin-souls/">Sin Souls</a>.</p>
</article>"""
    return page_shell(
        title="Cards in Drunken Goddess Reflux: Effects and Levels",
        desc="All 12 showdown cards in Drunken Goddess Reflux with exact effects, Sin Soul drink unlocks, and Level 1 to Max scaling thresholds.",
        rel_url="/cards/",
        body_cls="dgr-theme dgr-guide",
        data_format="database",
        main_html=main,
        extra_script=script,
    )


def build_endings_hub() -> str:
    endings = [
        ("goddess-regained", "Goddess Regained", "true", "True", 'Complete Level 4 and choose "Close Hell" while holding the Goddess Fragment. <a href="/goddess-fragment-true-ending/">Full route</a>'),
        ("riveder-le-stelle", "Riveder le Stelle", "true", 'True? ("True End?")', "Open the door with both keys before collecting all three Cursed Souls."),
        ("paradise-lost", "Paradise Lost", "happy", "Happy", 'Complete Level 4 and choose "Keep Toasting".'),
        ("a-toast-to-hell", "A Toast to Hell", "happy", "Happy", "Clear 99 Showdowns in Hell."),
        ("perdition", "Perdition", "bad", "Bad", "Lose a showdown with no candles left."),
        ("lussuria", "Lussuria", "bad", "Bad", "Enter Femme’s room three times in one run after Level 3+ Overkill wins."),
        ("cocytus", "Cocytus", "bad", "Bad", "Open the door while holding all three Cursed Souls and both keys."),
        ("darling-died", "Darling Died", "bad", "Bad", "Lose by Overkill with a candle left, then fall on the stairs returning to the bar."),
        ("self-pollution", "Self-Pollution", "bad", "Bad", "Lower the YOU limit to 0 with Cool Off, then proceed to glass selection."),
        ("pandoras-box", "Pandora's Box", "bad", "Bad", "Examine the three paintings of the triptych in order."),
        ("behold-hell-is-within-you", "Behold, Hell Is Within You", "bad", "Bad", 'Fail to close Hell, or choose "Fear the pain of reality".'),
    ]
    badge_cls = {"true": "b-true", "happy": "b-happy", "bad": "b-bad"}
    tr_html = "".join(
        f'<tr data-type="{etype}"><td><a href="/endings/{slug}/"><strong>{e(name)}</strong></a></td>'
        f'<td><span class="badge {badge_cls[etype]}">{e(label)}</span></td>'
        f'<td>{cond}</td></tr>'
        for slug, name, etype, label, cond in endings
    )
    script = """<script>
(function(){
  var q = document.getElementById('ending-search');
  var btns = Array.prototype.slice.call(document.querySelectorAll('.filter-btn[data-filter]'));
  var rows = Array.prototype.slice.call(document.querySelectorAll('#endings-table tbody tr'));
  var count = document.getElementById('ending-count');
  var active = 'all';
  function apply(){
    var term = q ? q.value.trim().toLowerCase() : '';
    var shown = 0;
    rows.forEach(function(r){
      var matchType = active === 'all' || r.getAttribute('data-type') === active;
      var matchText = !term || r.textContent.toLowerCase().indexOf(term) !== -1;
      var ok = matchType && matchText;
      r.hidden = !ok;
      if(ok) shown++;
    });
    if(count) count.textContent = shown + ' / ' + rows.length + ' endings';
  }
  if(q) q.addEventListener('input', apply);
  btns.forEach(function(b){
    b.addEventListener('click', function(){
      active = b.getAttribute('data-filter');
      btns.forEach(function(x){ x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
      apply();
    });
  });
})();
</script>
"""
    main = f"""<article class="prose wide">
<header class="article-head">
<h1>All 11 Endings in Drunken Goddess Reflux</h1>
<p class="meta-line"><span>Drunken Goddess Reflux Guide · Updated 2026-12-28 · Ver. 1.0.2</span><span class="badge b-true">1 True</span><span class="badge b-happy">1 True? · 2 Happy</span><span class="badge b-bad">7 Bad</span></p>
<div class="answer-box"><p><strong>Complete ending list:</strong> Drunken Goddess Reflux features 11 official endings — 1 real True ending (Goddess Regained), 1 door True? ending (Riveder le Stelle), 2 Happy endings, and 7 Bad endings. Select any ending below for step-by-step requirements, or check the <a href="#secret-ending-check">12th secret ending note</a>.</p></div>
</header>
<h2 style="margin-top:.3em">Ending unlock table</h2>
<div class="filter-bar" role="search">
<label for="ending-search" class="note" style="position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0)">Search endings</label>
<input id="ending-search" class="filter-input" type="search" placeholder="Search ending name or trigger..." autocomplete="off">
<div class="filter-pills" role="group" aria-label="Filter by ending type">
<button type="button" class="filter-btn" data-filter="all" aria-pressed="true">All (11)</button>
<button type="button" class="filter-btn" data-filter="true" aria-pressed="false">True (2)</button>
<button type="button" class="filter-btn" data-filter="happy" aria-pressed="false">Happy (2)</button>
<button type="button" class="filter-btn" data-filter="bad" aria-pressed="false">Bad (7)</button>
</div>
<span id="ending-count" class="filter-count">11 / 11 endings</span>
</div>
<div class="scroll"><table id="endings-table">
<thead><tr><th>Ending</th><th>Type</th><th>How to unlock</th></tr></thead>
<tbody>{tr_html}</tbody>
</table></div>
{fig_html("/assets/frames/final-choice-hell.webp", 959, 540, "In-game final bar choice showing Femme Soule behind two shot glasses labeled Close Hell and Keep Toasting", "Final choices in Level 4 and door triggers determine which of the 11 endings plays.")}
<h2>Recommended route order</h2>
<ol>
<li><strong>Clear Levels 1–3 and grab Riveder le Stelle before the third Cursed Soul:</strong> Follow <a href="/how-to-use-keys/">How to use the keys</a> to open the door with 0–2 <a href="/characters/cursed-souls/">Cursed Souls</a> first, then collect the third Cursed Soul on a later run for <strong>Cocytus</strong> so you never lock yourself out of the door split.</li>
<li><strong>Finish the Level 4 routes:</strong> Unlock Asmoretto via <a href="/characters/sin-souls/">Lustful Soul I</a> and follow the <a href="/goddess-fragment-true-ending/">Goddess Fragment route</a> for <strong>Goddess Regained</strong> (Close Hell) and <strong>Paradise Lost</strong> (Keep Toasting, which unlocks <a href="/endings/a-toast-to-hell/">99 Showdowns in Hell</a>).</li>
<li><strong>Leave Self-Pollution and cleanup bad endings for last:</strong> Finish <a href="/endings/pandoras-box/">Pandora's Box</a> and save <a href="/endings/self-pollution/">Self-Pollution</a> for a dedicated run, since playing <a href="/cards/">Cool Off</a> permanently lowers your Max Intoxication for the rest of that run.</li>
</ol>
<h2 id="secret-ending-check">Is there a 12th secret ending?</h2>
<p><strong>No. The official Steam release of Drunken Goddess Reflux has exactly 11 endings</strong> (listed in the table above). Videos or clips showing an extra "Secret Ending With Femme Soule" come from an unofficial third-party Nexus Mods project called <strong>No Limit To Love</strong>, which adds a custom alternate ending, card, and scene outside the base game. For mod details and save backup steps, see <a href="/platforms/#mods">Mods &amp; translations</a>.</p>
</article>"""
    return page_shell(
        title="All 11 Endings in Drunken Goddess Reflux",
        desc="All 11 endings of Drunken Goddess Reflux with type and unlock condition, plus links to the true ending and key guides.",
        rel_url="/endings/",
        body_cls="dgr-theme dgr-guide",
        data_format="database",
        main_html=main,
        extra_script=script,
    )


def build_characters_hub() -> str:
    main = f"""<article class="prose wide">
<header class="article-head">
<h1>Characters in Drunken Goddess Reflux</h1>
<p class="meta-line"><span>Drunken Goddess Reflux Guide · Updated 2026-12-28 · Ver. 1.0.2</span><span class="badge b-green">Cast &amp; Souls</span></p>
<div class="answer-box"><p><strong>Cast overview:</strong> Pandemonium revolves around demon bartender <strong>Femme Soule</strong> (voiced in Japanese by <strong>Nanahira</strong>), the unnamed player character (a wandering soul), the seven <strong>Sin Souls</strong> that unlock drinks and cards, and the three <strong>Cursed Souls</strong> that decide the door ending.</p></div>
</header>
<h2 style="margin-top:.3em">Character roster</h2>
<div class="scroll"><table>
<thead><tr><th>Character</th><th>Role</th><th>Unlock or gameplay effect</th></tr></thead>
<tbody>
<tr><td><a href="/characters/femme-soule/"><strong>Femme Soule</strong></a></td><td>Demon of alcohol, hostess of Pandemonium (CV: Nanahira)</td><td>Main opponent. Pours shots, holds keys in Level 3, rotates <a href="/rules/">15 match rules</a>, and unlocks Lussuria via <a href="/characters/femme-soule/#room-scenes">room visits</a>.</td></tr>
<tr><td><strong>Wandering soul (you)</strong></td><td>Unnamed protagonist (no official character name)</td><td>Playable human patron trapped in Pandemonium bar throughout every showdown.</td></tr>
<tr><td><a href="/characters/sin-souls/"><strong>Sin Souls (7)</strong></a></td><td>Pride, Sloth, Lust, Wrath, Greed, Envy, Gluttony</td><td>Each Sin Soul unlocks one specialty drink and its tied showdown card.</td></tr>
<tr><td><a href="/characters/cursed-souls/"><strong>Cursed Souls (3)</strong></a></td><td>Souls found at the restroom mirror</td><td>Decide whether opening the door gives Cocytus or Riveder le Stelle.</td></tr>
<tr><td><strong>Black bunny</strong></td><td>Hidden collectible</td><td>Appears randomly (including in Femme's room); awards 50 coins and an achievement.</td></tr>
<tr><td><strong>Other patrons</strong></td><td>Unnamed background guests</td><td>Appear inside Pandemonium bar scenes.</td></tr>
</tbody>
</table></div>
{fig_html("/assets/frames/intro-femme.webp", 959, 540, "In-game opening scene of Femme Soule behind the Pandemonium bar counter", "Femme Soule hosts every showdown at the Pandemonium bar counter.")}
<h2>Key character guides</h2>
<ul>
<li><a href="/characters/femme-soule/">Femme Soule</a> — bar stool prompts, Pukey Kiss interaction, and Lussuria.</li>
<li><a href="/characters/sin-souls/">Sin Souls &amp; drinks</a> — full 7-soul table linking each drink to its card.</li>
<li><a href="/characters/cursed-souls/">Cursed Souls</a> — mirror spawn condition and door ending split.</li>
</ul>
<h2 id="not-characters">Names that are not characters</h2>
<p>Several frequently searched names in Drunken Goddess Reflux refer to drinks or endings rather than separate cast members:</p>
<ul>
<li><strong>Astaquila:</strong> A special high-risk drink rolled by Femme's Deception from Level 3 onward (equal to half of Femme's current intoxication), not a character. See <a href="/drinks/#astaquila">Astaquila in the Drinks guide</a>.</li>
<li><strong>Asmoretto:</strong> The 1 ABV House Special drink unlocked through Lustful Soul I that deals the Pukey Kiss card, not a character. See <a href="/drinks/#asmoretto">Asmoretto unlock steps</a>.</li>
<li><strong>Lussuria:</strong> A bad ending triggered by entering Femme Soule's private room three times after Level 3+ Overkill wins (named after Dante's Circle of Lust), not a separate character. See <a href="/endings/lussuria/">Lussuria ending guide</a>.</li>
</ul>
</article>"""
    return page_shell(
        title="Characters in Drunken Goddess Reflux",
        desc="The characters of Drunken Goddess Reflux: Femme Soule, the Sin Souls, the Cursed Souls and the player.",
        rel_url="/characters/",
        body_cls="dgr-theme dgr-guide",
        data_format="other",
        main_html=main,
    )


def build_femme_page() -> str:
    main = f"""<article class="prose">
<header class="article-head">
<h1>Femme Soule</h1>
<p class="meta-line"><span>Drunken Goddess Reflux Guide · Updated 2026-12-17 · Ver. 1.0.1</span><span class="badge b-true">Main Antagonist</span></p>
<div class="answer-box"><p><strong>Femme Soule</strong> (voiced by <strong>Nanahira</strong>) is the demon bartender of Pandemonium and your opponent in every showdown. She manages the bar stool key prompts, rotates <a href="/rules/">15 Femme's Deception rules</a>, absorbs redirected intoxication from Pukey Kiss, and governs the private room scenes and Lussuria ending.</p><p><a href="#room-scenes">Room scenes &amp; NSFW check</a> · <a href="#voice">Voice actor &amp; credits</a> · <a href="#origin">Name meaning</a></p></div>
</header>
<h2>What matters for gameplay</h2>
<ul>
<li><strong>Keys in Level 3:</strong> She swallows the Silver and Golden keys entering Level 3 and returns them after your third Level 3 win. Spend them at her stool via the <a href="/how-to-use-keys/">keys guide</a>.</li>
<li><strong>Femme's Deception rules:</strong> Every three glasses she drinks, she rolls a new match rule (see <a href="/rules/">all 15 rules &amp; reroll costs</a>).</li>
<li><strong>Pukey Kiss &amp; Goddess Fragment:</strong> Redirecting intoxication onto her with <a href="/cards/">Pukey Kiss</a> and winning the match unlocks the <a href="/goddess-fragment-true-ending/">Goddess Fragment</a>.</li>
<li><strong>Lussuria ending:</strong> Beating her by Overkill and visiting her room three times triggers <a href="/endings/lussuria/">Lussuria</a>.</li>
</ul>
{fig_html("/assets/frames/intro-femme.webp", 959, 540, "In-game opening scene of Femme Soule behind the Pandemonium bar counter", "Femme Soule — hostess of Pandemonium.", eager=False)}
<h2 id="room-scenes">Femme's room scenes, Pukey Kiss &amp; NSFW / nudity check</h2>
<p><strong>No explicit nudity or adult-only sexual scenes appear in the Steam release.</strong> Steam App 4150720 carries only Content Descriptor ID 5 (heavy alcohol consumption, intoxication, and vomiting) with no age gate and no Steam adult sexual-content tag (see full rating details on <a href="/platforms/#content-rating">Platforms &amp; Content Rating</a>). Femme's room and card animations use suggestive dialogue and obsessive comedy rather than explicit imagery.</p>
<ul>
<li><strong>How to enter Femme's private room:</strong> Defeat Femme by <strong>Overkill (+10 or more over her cap)</strong> on Level 3 or higher, then accept the room invitation to trigger the <em>One-Night Stand</em> event.</li>
<li><strong>What happens on visits 1, 2 and 3:</strong> Visit 1 unlocks <strong>Lustful Soul I</strong> (<a href="/drinks/#asmoretto">Asmoretto</a>) in bar exploration and lets you inspect Femme's table note, the <a href="/endings/pandoras-box/">1st triptych painting</a>, and a random <a href="/notes/">Black Bunny</a>. Visit 2 is a safe repeat visit. Visit 3 immediately ends the run with the <a href="/endings/lussuria/">Lussuria</a> bad ending cutscene.</li>
<li><strong>Pukey Kiss animation:</strong> Buy Lustful Soul I after Visit 1, drink <strong>Asmoretto</strong> in a match to draw <strong>Pukey Kiss</strong>, and play it on your turn to trigger the kiss redirection scene that unlocks the <a href="/goddess-fragment-true-ending/">Goddess Fragment</a> on a win.</li>
</ul>
<h2 id="origin">Name meaning, protagonist name and Japanese title</h2>
<ul>
<li><strong>Femme Soule's name:</strong> A French/Japanese wordplay combining <em>femme saoule</em> ("drunk woman") with <em>soul</em> and <em>sour</em> cocktail cues, matching her role as Pandemonium's alcohol demon.</li>
<li><strong>Main character (player) name:</strong> The player character has no official name and is presented as an unnamed human patron / wandering soul caught in Hell's bar.</li>
<li><strong>Original Japanese title:</strong> Released in Japan and early Steam builds under the subtitle <em>PUKEY GODDESS SHOT TRICK</em> (<em>酒鬼女神的酒诡</em>), developed by <strong>WHO YOU</strong> and published by <strong>Alliance Arts</strong>.</li>
</ul>
<h2 id="voice">Who voices Femme Soule? Voice &amp; staff credits</h2>
<p><strong>Femme Soule is voiced by Japanese singer and voice actress Nanahira (ななひら).</strong> The game features Japanese voice audio exclusively—selecting English or any of the other 14 text languages keeps Nanahira's Japanese voice lines with localized subtitles.</p>
<div class="scroll"><table>
<thead><tr><th>Role</th><th>Official Steam Credit</th></tr></thead>
<tbody>
<tr><td><strong>Femme Soule Voice (CV)</strong></td><td><strong>Nanahira</strong> (Japanese full audio only)</td></tr>
<tr><td><strong>Producer / Director / Scenario</strong></td><td>WHO YOU (Fuyuki Hayashi)</td></tr>
<tr><td><strong>Art Director / Character Design / Animation</strong></td><td>odyk</td></tr>
<tr><td><strong>Lead Game Designer</strong></td><td>Masatoshi Tokuoka</td></tr>
<tr><td><strong>Insert Illustration</strong></td><td>Hajime Ueda</td></tr>
<tr><td><strong>Theme Song ("DEMON'S SHOT") &amp; BGM</strong></td><td>Aiobahn +81 (composition/arrangement) · DEMONDICE (lyrics &amp; vocals)</td></tr>
</tbody></table></div>
</article>"""
    return page_shell(
        title="Femme Soule in Drunken Goddess Reflux",
        desc="Who Femme Soule is in Drunken Goddess Reflux, and how she connects to Pukey Kiss, the keys and the endings.",
        rel_url="/characters/femme-soule/",
        body_cls="dgr-theme dgr-guide",
        data_format="other",
        main_html=main,
    )


def build_sin_souls_page() -> str:
    main = f"""<article class="prose wide">
<header class="article-head">
<h1>Sin Souls and Their Drinks</h1>
<p class="meta-line"><span>Drunken Goddess Reflux Guide · Updated {UPDATED} · Steam PC</span><span class="badge b-green">7 Sin Souls</span></p>
<div class="answer-box"><p><strong>How Sin Souls work:</strong> Each of the seven Sin Souls unlocks one specialty drink at the bar, and drinking it adds its corresponding deception card to your showdown options.</p></div>
</header>
<h2 style="margin-top:.3em">Sin Souls &amp; drink unlocks</h2>
<div class="scroll"><table>
<thead><tr><th>Sin Soul</th><th>Sin</th><th>Drink unlocked</th><th>Card from that drink</th></tr></thead>
<tbody>
<tr><td><strong>Prideful Soul I</strong></td><td>Pride</td><td>Lucifabsinthe</td><td><a href="/cards/">Heaven or Hell</a></td></tr>
<tr><td><strong>Slothful Soul I</strong></td><td>Sloth</td><td>Belphemead</td><td><a href="/cards/">Bell of Confusion</a></td></tr>
<tr><td><strong>Lustful Soul I</strong></td><td>Lust</td><td>Asmoretto (1 ABV) — after visiting Femme's room</td><td><a href="/cards/">Pukey Kiss</a></td></tr>
<tr><td><strong>Wrathful Soul I</strong></td><td>Wrath</td><td>Satavodka (5 ABV)</td><td><a href="/cards/">Breakthrough</a></td></tr>
<tr><td><strong>Greedy Soul I</strong></td><td>Greed</td><td>Mammotreau (5 ABV)</td><td><a href="/cards/">Demon's Blessing</a></td></tr>
<tr><td><strong>Envious Soul I</strong></td><td>Envy</td><td>Leviavit (5 ABV) — after unlocking 4 other House Specials</td><td><a href="/cards/">Resetting Shot</a></td></tr>
<tr><td><strong>Gluttonous Soul I</strong></td><td>Gluttony</td><td>Beelzebourbon (5 ABV)</td><td><a href="/cards/">Doping</a></td></tr>
</tbody>
</table></div>
{fig_html("/assets/frames/showdown-bottles.webp", 959, 540, "In-game Level 1 Round 1 showdown showing liquor bottles with ABV labels and the House Special bonus counter", "Unlocking Sin Souls expands the bar's specialty drinks and showdown card pool.")}
<h2>Unlock prerequisites &amp; priority</h2>
<ul>
<li><strong>Lustful Soul I (50 coins):</strong> Appears after you visit Femme's room via a Level 3+ Overkill win (One-Night event). Buy it first to unlock <strong>Asmoretto</strong> and <strong>Pukey Kiss</strong> for the <a href="/goddess-fragment-true-ending/">Goddess Fragment route</a>.</li>
<li><strong>Envious Soul I (50 coins):</strong> Becomes available after you unlock four other House Special drinks.</li>
<li>For ABV values on all 12 drinks (including Base Pool, Water, Hellspirytus, and Astaquila), see the <a href="/drinks/">All 12 drinks &amp; ABV database</a>.</li>
</ul>
</article>"""
    return page_shell(
        title="Sin Souls and Their Drinks in Drunken Goddess Reflux",
        desc="The seven Sin Souls of Drunken Goddess Reflux and the drink each one unlocks, with links to the cards that use them.",
        rel_url="/characters/sin-souls/",
        body_cls="dgr-theme dgr-guide",
        data_format="other",
        main_html=main,
    )


def build_cursed_souls_page() -> str:
    main = f"""<article class="prose">
<header class="article-head">
<h1>Cursed Souls</h1>
<p class="meta-line"><span>Drunken Goddess Reflux Guide · Updated {UPDATED} · Steam PC</span><span class="badge b-bad">3 Cursed Souls</span></p>
<div class="answer-box"><p><strong>Where to find them:</strong> Inspect the <strong>restroom mirror</strong> after losing a showdown while you still have at least one candle left. Collecting all three changes the ending you get when opening the door with both keys.</p></div>
</header>
{fig_html("/assets/frames/ending-cocytus.webp", 959, 540, "In-game cutscene showing Femme Soule peering through a dark doorway asking Are you really my Darling", "Holding all three Cursed Souls changes the door cutscene to Cocytus.", eager=True)}
<h2>Spawn conditions</h2>
<ul>
<li><strong>Location:</strong> Restroom mirror.</li>
<li><strong>Trigger:</strong> Lose a showdown with at least one candle remaining, then check the mirror.</li>
</ul>
<h2>How Cursed Souls split the door endings</h2>
<ul>
<li><strong>Hold all 3 Cursed Souls + both keys →</strong> Ask Femme to open the door to trigger the bad ending <a href="/endings/cocytus/">Cocytus</a>.</li>
<li><strong>Hold fewer than 3 Cursed Souls + both keys →</strong> Open the door to trigger <a href="/endings/riveder-le-stelle/">Riveder le Stelle</a> ("True End?").</li>
</ul>
<p>See <a href="/how-to-use-keys/">How to use the keys</a> for the full Silver and Golden key steps before choosing which door branch to trigger.</p>
</article>"""
    return page_shell(
        title="Cursed Souls in Drunken Goddess Reflux",
        desc="Where to find all three Cursed Souls at the restroom mirror in Drunken Goddess Reflux and how they split Cocytus vs Riveder le Stelle.",
        rel_url="/characters/cursed-souls/",
        body_cls="dgr-theme dgr-guide",
        data_format="other",
        main_html=main,
    )


def build_ending_pages() -> None:
    specs = [
        {
            "slug": "goddess-regained",
            "title": "Goddess Regained Ending in Drunken Goddess Reflux",
            "desc": "Reach Goddess Regained in Drunken Goddess Reflux. Get the fragment, choose the Level 3 dialogue and confirm Close Hell at the final glass.",
            "h1": "Goddess Regained",
            "badge": ("True End", "b-true"),
            "unlock": 'At the two glasses after Level 4, pick “Close Hell” and confirm “I’m sure”. At the Level 3 stool, you need the Goddess Fragment and “Swallow the pain of reality” to get this far.',
            "steps": [
                "Unlock Asmoretto via Lustful Soul I, then win a showdown after drinking Asmoretto and using Pukey Kiss to obtain the Goddess Fragment.",
                'After three Level 3 wins, sit at the stool with both keys and the fragment. Choose "I want to close Hell" and "Swallow the pain of reality".',
                "Win 3 rounds in Level 4.",
                'At the final glass, pick "Close Hell" and confirm with "I\'m sure".',
            ],
            "tips": [
                "Got Riveder le Stelle? You opened the door. Got Behold, Hell Is Within You? Check for the <a href=\"/goddess-fragment-true-ending/\">fragment</a> and choose Swallow the pain of reality at the stool.",
                'Sister ending: picking "Keep Toasting" on the exact same route unlocks <a href="/endings/paradise-lost/">Paradise Lost</a>.',
            ],
            "img": ("/assets/frames/final-choice-hell.webp", 959, 540, "In-game Level 4 decision showing Femme Soule behind the Close Hell and Keep Toasting shot glasses"),
            "extra_sections": """<h2 id="meaning">True ending explained &amp; best ending comparison</h2>
<p><strong>Goddess Regained</strong> is the only complete true ending in Drunken Goddess Reflux: you refuse to stay trapped in Pandemonium's drinking loop, close Hell with the Goddess Fragment, and break free from Femme Soule's cycle of vice.</p>
<div class="scroll"><table>
<thead><tr><th>Ending</th><th>Label</th><th>Key Difference</th></tr></thead>
<tbody>
<tr><td><strong>Goddess Regained</strong></td><td><span class="badge b-true">True End</span></td><td>Requires the Goddess Fragment, Level 4, and choosing <strong>Close Hell</strong>.</td></tr>
<tr><td><a href="/endings/riveder-le-stelle/">Riveder le Stelle</a></td><td><span class="badge b-true">True End?</span></td><td>Opens the Level 3 door without closing Hell (requires fewer than 3 Cursed Souls).</td></tr>
<tr><td><a href="/endings/paradise-lost/">Paradise Lost</a></td><td><span class="badge b-happy">Happy End</span></td><td>Same Level 4 route, but picking <strong>Keep Toasting</strong> keeps you in the bar and unlocks <a href="/endings/a-toast-to-hell/">99 Showdowns in Hell</a>.</td></tr>
</tbody></table></div>""",
        },
        {
            "slug": "riveder-le-stelle",
            "title": "Riveder le Stelle Ending in Drunken Goddess Reflux",
            "desc": "How to get the Riveder le Stelle ending in Drunken Goddess Reflux: True End? door unlock condition and steps.",
            "h1": "Riveder le Stelle",
            "badge": ('True? ("True End?")', "b-true"),
            "unlock": "After three Level 3 wins, choose “I want to open the door” at the stool with both keys and zero, one or two Cursed Souls.",
            "steps": [
                "Collect the Silver and Golden keys and clear 3 wins in Level 3 so Femme returns them.",
                "Make sure you have fewer than three Cursed Souls from the restroom mirror.",
                'Speak with Femme at her stool and pick "I want to open the door".',
            ],
            "tips": [
                'The game labels this "True End?", but <a href="/endings/goddess-regained/">Goddess Regained</a> is the full Level 4 true ending.',
                'If you have two Cursed Souls, leave the third one in the restroom mirror. Opening the same door while holding all three <a href="/characters/cursed-souls/">Cursed Souls</a> triggers <a href="/endings/cocytus/">Cocytus</a> instead.',
            ],
            "img": ("/assets/frames/keys-at-stool.webp", 960, 540, "Both keys on the left side of Femme’s counter before the door choice"),
        },
        {
            "slug": "paradise-lost",
            "title": "Paradise Lost Ending in Drunken Goddess Reflux",
            "desc": "Unlock Paradise Lost in Drunken Goddess Reflux by taking the Goddess Fragment route and choosing Keep Toasting at the end of Level 4.",
            "h1": "Paradise Lost",
            "badge": ("Happy End", "b-happy"),
            "unlock": 'Complete Level 4 and choose "Keep Toasting" at the final glass.',
            "steps": [
                "Follow the Goddess Fragment setup with Asmoretto and Pukey Kiss.",
                'After three Level 3 wins, sit at the stool with both keys and the fragment. Choose "I want to close Hell" and "Swallow the pain of reality".',
                "Win 3 rounds in Level 4.",
                'At the final glass, choose "Keep Toasting" and confirm with "I’m sure" to unlock 99 Showdowns in Hell.',
            ],
            "tips": [
                'Only the final choice separates this happy ending from <a href="/endings/goddess-regained/">Goddess Regained</a>.',
            ],
            "img": ("/assets/frames/final-choice-hell.webp", 959, 540, "In-game Level 4 final choice screen with the Keep Toasting shot glass on the right"),
            "extra_sections": """<h2 id="comparison">Paradise Lost vs Goddess Regained &amp; getting both in one run</h2>
<div class="scroll"><table>
<thead><tr><th>Level 4 Glass</th><th>Ending</th><th>Unlocks Next</th></tr></thead>
<tbody>
<tr><td><strong>Keep Toasting</strong> (+ "I'm sure")</td><td><strong>Paradise Lost</strong> (<span class="badge b-happy">Happy End</span>)</td><td>Adds <strong>99 Showdowns in Hell</strong> (<a href="/endings/a-toast-to-hell/">A Toast to Hell</a>) to the title menu</td></tr>
<tr><td><strong>Close Hell</strong> (+ "I'm sure")</td><td><a href="/endings/goddess-regained/">Goddess Regained</a> (<span class="badge b-true">True End</span>)</td><td>Concludes the story route</td></tr>
</tbody></table></div>
<p><strong>Fast dual-ending method on PC:</strong> During bar exploration right after winning Level 4 Round 3, quit to desktop, copy your <code>*.sav</code> files (see <a href="/beginner-guide/#save">save file path &amp; Steam Cloud steps</a>), pick <strong>Keep Toasting</strong> first to unlock 99 Showdowns in Hell, then restore the backup with Steam Cloud temporarily disabled to claim <strong>Close Hell</strong> without replaying Levels 1–4.</p>""",
        },
        {
            "slug": "a-toast-to-hell",
            "title": "A Toast to Hell Ending in Drunken Goddess Reflux",
            "desc": "How to get the A Toast to Hell ending in Drunken Goddess Reflux: Happy end unlock condition and steps.",
            "h1": "A Toast to Hell",
            "badge": ("Happy End", "b-happy"),
            "unlock": "Finish Paradise Lost to unlock 99 Showdowns in Hell on the title screen. Clear that challenge to earn A Toast to Hell.",
            "steps": [
                "At the final Level 4 glasses, choose Keep Toasting and confirm to get <a href=\"/endings/paradise-lost/\">Paradise Lost</a>. Return to the title menu and start 99 Showdowns in Hell.",
                "Watch the challenge counter. Starting the mode earns Engagement Shot. Clearing showdown 99 earns the ending.",
            ],
            "tips": [
                "This is a long endurance route — keep an eye on the in-game showdown counter, manage <a href=\"/rules/\">Femme's Deception rules</a> with coins, and lean on safe Water generation via <a href=\"/cards/\">Heaven or Hell</a>.",
            ],
            "img": ("/assets/frames/title-menu-v100.webp", 959, 540, "Drunken Goddess Reflux Ver. 1.0.0 title menu displaying the unlocked 99 Showdowns in Hell button"),
            "extra_sections": """<h2 id="mechanics">99 Showdowns scaling, coin skips &amp; Black Bunny rules</h2>
<p>99 Showdowns in Hell functions as Level 5. Femme's intoxication cap starts low in Round 1 and climbs steadily all the way to Round 99. You can spend earned coins between rounds to skip stretches of the gauntlet:</p>
<div class="scroll"><table>
<thead><tr><th>Mechanic</th><th>Straight (Normal)</th><th>Strong (Hard)</th><th>Notes</th></tr></thead>
<tbody>
<tr><td><strong>Round 99 Femme Cap</strong></td><td>258</td><td>387</td><td>Strong scales Femme's cap by 1.5× across the run</td></tr>
<tr><td><strong>Skip +5 Rounds</strong></td><td>400 coins</td><td>400 coins</td><td>80 coins per skipped round; make sure your deck and Player Level are ready</td></tr>
<tr><td><strong>Skip +10 Rounds</strong></td><td>800 coins</td><td>800 coins</td><td>Fastest way to shorten the middle grind once your coin bank grows</td></tr>
<tr><td><strong>Black Bunny Drops</strong></td><td>+50 coins only</td><td>+50 coins only</td><td>Bunnies in 99 Showdowns never drop <a href="/notes/">bar book notes</a>—switch to story mode for notes</td></tr>
</tbody></table></div>
<h2 id="strategy">Reliable strategy to clear Round 99</h2>
<ol>
<li><strong>Stay below 10 intoxication whenever possible:</strong> Consistency beats greedy damage in a 99-round marathon. Prioritize safe <a href="/cards/">Check</a> reads and low-risk turns instead of pushing your own meter to the brink.</li>
<li><strong>Build around Heaven or Hell + Water:</strong> Use your free drink change to fish for <strong>Lucifabsinthe</strong> (<a href="/cards/">Heaven or Hell</a>) and convert risky glasses into <strong>Water (−3 ABV)</strong> to keep your meter clean.</li>
<li><strong>Keep a 200–350 coin reserve for dangerous rules:</strong> Late rounds roll high-risk <a href="/rules/">Femme's Deception rules</a> such as <strong>Last Call</strong> (300 coins to swap), <strong>Femme's Blessing</strong> (300 coins), and <strong>Demon's Decree</strong> (200 coins). Always keep enough coins to reroll lethal rule combinations before spending on round skips.</li>
<li><strong>Avoid trap plays on high caps:</strong> Trying to brute-force every late round with unboosted attack cards or unnecessary high-ABV gambles drains candles quickly; save <strong>Demon's Blessing</strong> and <strong>Bell of Confusion</strong> for clean finishers when you already know the glasses.</li>
</ol>""",
        },
        {
            "slug": "perdition",
            "title": "Perdition Ending in Drunken Goddess Reflux",
            "desc": "How to unlock the Perdition bad ending in Drunken Goddess Reflux by losing a showdown with zero candles left, plus reset notes.",
            "h1": "Perdition",
            "badge": ("Bad End", "b-bad"),
            "unlock": "Lose a showdown with 0 candles remaining.",
            "steps": [
                "Enter a showdown with zero candles left (fastest early, before Player Level 3).",
                "Lose the showdown to trigger Perdition.",
            ],
            "tips": [
                "Perdition resets your story and key progress, so clear it on a fresh run rather than mid-route.",
            ],
            "img": ("/assets/frames/ending-perdition.webp", 959, 540, "In-game Perdition bad ending cutscene showing Femme Soule holding a blue soul flame"),
        },
        {
            "slug": "lussuria",
            "title": "Lussuria Ending in Drunken Goddess Reflux",
            "desc": "How to unlock the Lussuria bad ending in Drunken Goddess Reflux via Level 3+ Overkill wins and visiting Femme Soule's room three times.",
            "h1": "Lussuria",
            "badge": ("Bad End", "b-bad"),
            "unlock": "Enter Femme’s room three times in one run. From Level 3 onward, win by at least 10 over her limit and accept the room visit each time.",
            "steps": [
                "Read Femme’s limit on the right and add 10. At 72/78, you need 16 more points for an Overkill. A 6-point glass wins the round but misses the room.",
                "Keep your own meter below its limit. After the win, enter the room. Count the visits you complete, including the first one that unlocks Lustful Soul I.",
                "Repeat twice in the same run. If you are collecting paintings, inspect the first one during visit one or two. The third visit triggers Lussuria.",
            ],
            "tips": [
                "Trying for Goddess Regained instead? Stop after the first visit and put 50 coins toward <a href=\"/goddess-fragment-true-ending/\">Lustful Soul I</a>. For a normal win against a limit of 78, finish between 78 and 87.",
            ],
            "img": ("/assets/frames/ending-lussuria.webp", 959, 540, "In-game Lussuria cutscene with Femme Soule saying But if this is a dream I can do whatever I want right"),
            "extra_sections": """<h2 id="meaning">Lussuria ending explained &amp; room visit breakdown</h2>
<p><em>Lussuria</em> is the Italian word for lust—named after the Circle of Lust in Dante's <em>Inferno</em>. Accepting Femme's room invitation three times locks you into a permanent hedonistic loop with her instead of escaping or closing Hell.</p>
<div class="scroll"><table>
<thead><tr><th>Room Visit</th><th>What Unlocks</th><th>Run Continues?</th></tr></thead>
<tbody>
<tr><td><strong>1st visit</strong></td><td>Unlocks <strong>Lustful Soul I</strong> (Asmoretto / Pukey Kiss) in bar exploration and lets you inspect the <a href="/endings/pandoras-box/">1st painting</a></td><td>Yes — stop here for the <a href="/goddess-fragment-true-ending/">true ending</a></td></tr>
<tr><td><strong>2nd visit</strong></td><td>Safe warning visit; second chance to inspect the room painting or Femme's table note</td><td>Yes — one more visit ends the run</td></tr>
<tr><td><strong>3rd visit</strong></td><td>Triggers the <strong>Lussuria</strong> bad ending and Steam achievement</td><td>No — ends the current run</td></tr>
</tbody></table></div>""",
        },
        {
            "slug": "cocytus",
            "title": "Cocytus Ending in Drunken Goddess Reflux",
            "desc": "How to unlock the Cocytus bad ending in Drunken Goddess Reflux by holding all three Cursed Souls and both keys when opening the door.",
            "h1": "Cocytus",
            "badge": ("Bad End", "b-bad"),
            "unlock": "Open the door while holding all three Cursed Souls and both keys.",
            "steps": [
                "Collect all three Cursed Souls from the restroom mirror after non-fatal losses.",
                "Hold both the Silver and Golden keys after Level 3.",
                'Ask Femme at her bar stool to open the door.',
            ],
            "tips": [
                "This ending awards the hidden achievement <strong>I'm In</strong> (#08). The separate COCYTUS achievement (#33) comes from waking in the restroom after a loss with a candle.",
                'If you want <a href="/endings/riveder-le-stelle/">Riveder le Stelle</a> instead, open the door <em>before</em> picking up the third <a href="/characters/cursed-souls/">Cursed Soul</a>.',
            ],
            "img": ("/assets/frames/ending-cocytus.webp", 959, 540, "In-game Cocytus doorway cutscene with Femme Soule asking Are you really my Darling"),
        },
        {
            "slug": "darling-died",
            "title": "Darling Died Ending in Drunken Goddess Reflux",
            "desc": "How to unlock the Darling Died bad ending in Drunken Goddess Reflux by suffering an Overkill loss (10+ over max) then taking the restroom stairs.",
            "h1": "Darling Died",
            "badge": ("Bad End", "b-bad"),
            "unlock": "Lose by at least 10 over your limit with a candle left. Try to return to the bar from the restroom. A fall on the stairs triggers Darling Died.",
            "steps": [
                "Lose a showdown by Overkill (pushing your intoxication at least 10 over your max limit).",
                "Take the door back toward the bar. If you make it upstairs safely, repeat the Overkill loss while you still have a candle.",
            ],
            "tips": [
                "At 18/24 you need a gain of 16 to reach 34. Keep Femme below her limit or the result is a draw. Losing with zero candles leads to Perdition.",
            ],
            "img": ("/assets/frames/ending-darling-died.webp", 959, 540, "In-game DARLING DIED red ending title screen on black background"),
            "extra_sections": """<h2 id="odds">Why Darling Died did not trigger (stairs odds &amp; save reload trap)</h2>
<ul>
<li><strong>Community-reported stairs fall rate:</strong> Climbing back up from the restroom after an Overkill loss does not guarantee a fall on the first try. Community testing reports roughly a <strong>50% chance</strong> before the ending is unlocked (dropping to roughly <strong>5%</strong> on later runs once unlocked).</li>
<li><strong>Do not reload the restroom autosave to farm the fall:</strong> The restroom autosave does not preserve the live Overkill-loss flag. Quitting and reloading inside the restroom sends you safely back upstairs instead of rolling the fatal fall—always trigger the Overkill loss live and walk up immediately.</li>
<li><strong>Quick Overkill loss checklist:</strong> Confirm you hold at least <strong>1 candle</strong> (Player Level 3+), finish at least <strong>+10 above</strong> your YOU cap (for example, <strong>34+</strong> on a 24 cap; check exact numbers in the <a href="/strategy/#calculator">Overkill calculator</a>), and make sure Femme stays below her own limit so the round does not become a draw.</li>
</ul>""",
        },
        {
            "slug": "self-pollution",
            "title": "Self-Pollution Ending in Drunken Goddess Reflux",
            "desc": "How to get the Self-Pollution ending in Drunken Goddess Reflux: Secret bad end unlock condition and steps.",
            "h1": "Self-Pollution",
            "badge": ("Bad End · Secret", "b-bad"),
            "unlock": "Use Cool Off to bring the limit on the YOU meter to zero, then proceed to glass selection. A reading of 0/12 still leaves a limit of 12.",
            "steps": [
                "<strong>Leave Self-Pollution for last:</strong> Finish your main story endings first, then start a dedicated run. Every <strong>Cool Off</strong> max-intoxication penalty carries across rounds and continues for the rest of that run (your Player Level, coins, and achievements are never lost).",
                "<strong>Check your starting YOU limit first:</strong> Look for the ice pick on <strong>Cool Off</strong> (drawn from Hellmouth and Hellquila). Starting limits that are multiples of 3 (such as 15, 18, 21, 24, or 30) step cleanly through <code>... → 6 → 3 → 0</code> using Lv. 1 Cool Off (−3 max each cast).",
                "<strong>Keep 2+ current intoxication for the final cast:</strong> Drink low-ABV shots such as Hellmouth (1 ABV) to meet Cool Off's Required Intoxication without hitting your limit, then reduce the bottom YOU limit number to <strong>0</strong>.",
                "<strong>Proceed to glass selection at 0 Max:</strong> Once the YOU limit reads 0, advance to glass selection to trigger the Self-Pollution bad ending and hidden achievement.",
            ],
            "tips": [
                'If your Max Intoxication lands on <strong>1 or 2</strong>, that run is bricked for Self-Pollution because hitting your cap makes you puke before you can hold the 2 current intoxication required for Lv. 1 Cool Off. Start a fresh run and align your cap to a multiple of 3 early.',
                'You can review every Cool Off tier alongside other card thresholds on the <a href="/cards/">Cards table</a> or check <a href="/rules/">Femme\'s Blessing (−10 max)</a> in the rules database.',
            ],
            "img": ("/assets/frames/ending-self-pollution.webp", 959, 540, "In-game showdown screen showing Femme Soule reacting with shocked eyes and dialogue I'm glad you died for me"),
            "extra_sections": """<h2 id="cool-off-math">Cool Off levels &amp; avoiding the Max 1 or 2 trap</h2>
<p>Cool Off scales up automatically as you buy Lost Souls and reach higher current intoxication. Watch both <strong>Required Intoxication</strong> and <strong>Max Reduction</strong> before playing the card:</p>
<div class="scroll"><table>
<thead><tr><th>Cool Off Tier</th><th>Unlock</th><th>Required Intoxication</th><th>Current Change</th><th>Max Limit Change</th></tr></thead>
<tbody>
<tr><td><strong>Lv. 1 (Base)</strong></td><td>Default</td><td>2</td><td>−8</td><td><strong>−3</strong></td></tr>
<tr><td><strong>Lv. 2</strong></td><td>Lost Soul I</td><td>14</td><td>−8</td><td><strong>−2</strong></td></tr>
<tr><td><strong>Lv. 3</strong></td><td>Lost Soul II</td><td>26</td><td>−8</td><td><strong>−1</strong></td></tr>
<tr><td><strong>MAX</strong></td><td>Lost Soul III</td><td>38</td><td>−10</td><td><strong>−1</strong></td></tr>
</tbody></table></div>
<ul>
<li><strong>Why Max 1 or 2 locks the run:</strong> Matching your Max Intoxication exactly triggers a puke, and Lv. 1 Cool Off requires at least <strong>2 current intoxication</strong>. At Max 1 or Max 2, you cannot hold 2 intoxication safely without overflowing, so the final cast is impossible.</li>
<li><strong>How to align a non-multiple of 3:</strong> While your cap is still high, use one upgraded cast deliberately to land on a multiple of 3—for example, one Lv. 2 cast (−2 max) shifts <code>20 → 18</code>, and one Lv. 3 cast (−1 max) shifts <code>28 → 27</code>. Adding a Virtue Soul or <a href="/characters/cursed-souls/">Cursed Soul</a> before cutting your cap down can also align the number onto a multiple of 3.</li>
</ul>
<h2 id="avoid-lockout">Already bought Lost Souls? Control tier &amp; speed up</h2>
<ul>
<li><strong>Force Lv. 1 Cool Off (−3 max):</strong> Even if you already own Lost Souls I–III, a card plays at the highest unlocked tier whose Required Intoxication you meet. Keep your current intoxication between <strong>2 and 13</strong> to lock Cool Off at Lv. 1 (−3 max). Once your Max drops to 12 or lower, you can never reach 14 anyway, so every remaining cast is Lv. 1.</li>
<li><strong>Speed up high-cap runs with Femme's Blessing:</strong> On high Player Levels (up to 34 base Max at Level 20), letting <a href="/rules/">Femme's Blessing</a> trigger on Level 4 or 99 Showdowns removes <strong>10 Max Intoxication</strong> in one turn. Check the post-penalty number first so it still lines up cleanly to <code>3 → 0</code>.</li>
</ul>""",
        },
        {
            "slug": "pandoras-box",
            "title": "Pandora's Box Ending in Drunken Goddess Reflux",
            "desc": "How to get the Pandora's Box ending in Drunken Goddess Reflux: exact 1-2-3 locations of all three paintings.",
            "h1": "Pandora's Box",
            "badge": ("Bad End", "b-bad"),
            "unlock": "Inspect the three paintings of Femme in strict 1-2-3 order: Femme's Room → Restroom → Main Bar (next to the suit of armor).",
            "steps": [
                "<strong>1st painting (Femme's Room):</strong> Win a match by Overkill (10+ over max intoxication) on Level 3+ to wake up in Femme's private room, then inspect the wall painting before leaving.",
                "<strong>2nd painting (Restroom):</strong> Deliberately lose a showdown (with a candle left) so you wake up in the restroom, then inspect the painting inside the restroom.",
                "<strong>3rd painting (Main Bar):</strong> Head into the main bar area and inspect the final painting right beside the suit of armor / knight statue.",
            ],
            "tips": [
                "You do not need to view all three paintings in a single exploration phase — progress carries across runs — but you must inspect them in the strict 1 → 2 → 3 sequence.",
                "The second painting in the restroom only registers properly after you have inspected the first painting in Femme's room.",
            ],
            "img": ("/assets/frames/pandora-painting-1.webp", 959, 540, "In-game close-up of the first triptych painting in Femme's room displaying They are born into"),
            "extra_figs": [
                ("/assets/frames/pandora-painting-2.webp", 959, 540, "In-game close-up of the second triptych painting in the restroom displaying They give birth without", "2nd painting (Restroom): inspect after losing a showdown with a candle left."),
                ("/assets/frames/pandora-painting-3.webp", 960, 540, "In-game close-up of the third triptych painting in the main bar displaying Born fragile they live with all their", "3rd painting (Main Bar beside the suit of armor): triggers Pandora's Box when inspected last."),
            ],
        },
        {
            "slug": "behold-hell-is-within-you",
            "title": "Behold, Hell Is Within You Ending in Drunken Goddess Reflux",
            "desc": "Unlock Behold, Hell Is Within You in Drunken Goddess Reflux at the Level 3 stool, with or without the Goddess Fragment. See which choice ends the run.",
            "h1": "Behold, Hell Is Within You",
            "badge": ("Bad End", "b-bad"),
            "unlock": 'At the Level 3 stool, choose "I want to close Hell" without the Goddess Fragment, or take the Fear option with it.',
            "steps": [
                "Win three rounds in Level 3 and wait for Femme to return the Silver and Golden keys.",
                'Sit at her stool and choose "I want to close Hell." Without the fragment, this ends the run. If you have it, pick "Fear the pain of reality" to get the same ending.',
            ],
            "tips": [
                'If you expected Level 4, check whether you chose Fear at the second prompt. Choosing "Swallow the pain of reality" starts Level 4. For the true ending, follow <a href="/goddess-fragment-true-ending/">Goddess Fragment &amp; true ending</a> and pick "Close Hell" + "I\'m sure".',
            ],
            "img": ("/assets/frames/ending-behold-hell.webp", 959, 540, "In-game Behold Hell Is Within You cutscene showing Femme Soule holding a blue flame with dialogue Living dying none of that matters"),
        },
    ]

    for s in specs:
        stamp = "2026-12-12 · Steam PC" if s["slug"] in {"goddess-regained", "behold-hell-is-within-you", "paradise-lost", "cocytus"} else f"{UPDATED} · Ver. 1.0.0"
        if s["slug"] in {"behold-hell-is-within-you","goddess-regained","lussuria","riveder-le-stelle","a-toast-to-hell","darling-died","self-pollution"}:
            stamp = "2026-12-13 · Steam PC"
        if s["slug"] in {"goddess-regained", "a-toast-to-hell", "lussuria"}:
            stamp = "2026-12-15 · Ver. 1.0.1"
        if s["slug"] in {"darling-died", "paradise-lost"}:
            stamp = "2026-12-17 · Ver. 1.0.1"
        if s["slug"] == "self-pollution":
            stamp = "2026-12-28 · Ver. 1.0.2"
        steps_li = "".join(f"<li>{x}</li>" for x in s["steps"])
        tips_li = "".join(f"<li>{x}</li>" for x in s["tips"])
        extra_sections = s.get("extra_sections", "")
        src, w, h, alt = s["img"]
        badge_label, badge_cls = s["badge"]
        extra_html = "".join(fig_html(esrc, ew, eh, ealt, ecap) for esrc, ew, eh, ealt, ecap in s.get("extra_figs", []))
        if s["slug"] == "riveder-le-stelle":
            extra_html += fig_html("/assets/frames/ending-cocytus.webp",959,540,"Femme looks through the doorway on the Cocytus branch","If you see the Cocytus scene, you opened the door with all three Cursed Souls. Leave at least one behind on your next attempt.")
        if s["slug"] == "behold-hell-is-within-you":
            extra_html += fig_html("/assets/frames/keys-at-stool.webp",960,540,"Femme across the bar with both keys back on display","Choose I want to close Hell here. The door choice leads to a different ending.")
        if s["slug"] == "goddess-regained":
            extra_html += fig_html("/assets/frames/overkill-bonus.webp",959,540,"Femme over her limit in a Level 3 win","If you still need the fragment, first win by 10 or more above Femme’s limit to reach her room.")
        if s["slug"] == "a-toast-to-hell":
            extra_html += fig_html("/assets/frames/final-choice-hell.webp",959,540,"The two Level 4 glasses","Pick Keep Toasting at this choice to unlock the challenge.")
        if s["slug"] == "paradise-lost":
            extra_html += fig_html("/assets/frames/title-menu-v100.webp",959,540,"Title screen displaying the unlocked 99 Showdowns in Hell challenge button","Confirming Keep Toasting unlocks 99 Showdowns in Hell on the title menu.")
        if s["slug"] in {"lussuria","darling-died","self-pollution"}:
            extra_html += fig_html("/assets/frames/overkill-bonus.webp" if s["slug"] == "lussuria" else "/assets/frames/showdown-bottles.webp",959,540,
                "Femme at 121 out of 78" if s["slug"] == "lussuria" else "The YOU meter beside the opening deal",
                {"lussuria":"121 against 78 clears the Overkill threshold of 88. Count one room visit if you enter.",
                 "darling-died":"With a limit of 19, an Overkill loss requires at least 29 on your side.",
                 "self-pollution":"Read the bottom number under YOU. Cool Off needs to reduce that limit to zero."}[s["slug"]])
        main = f"""<article class="prose">
<header class="article-head">
<h1>{e(s["h1"])}</h1>
<p class="meta-line"><span>Drunken Goddess Reflux Guide · Updated {stamp}</span><span class="badge {badge_cls}">{e(badge_label)}</span></p>
<div class="answer-box"><p><strong>How to unlock:</strong> {e(s["unlock"])}</p></div>
</header>
{fig_html(src, w, h, alt, eager=True)}
<h2>Steps</h2>
<ol>{steps_li}</ol>
{extra_html}
{extra_sections}
<h2>Route notes</h2>
<ul>{tips_li}</ul>
</article>"""
        html_out = page_shell(
            title=s["title"],
            desc=s["desc"],
            rel_url=f'/endings/{s["slug"]}/',
            body_cls="dgr-theme dgr-guide",
            data_format="other",
            main_html=main,
        )
        write_page(f'endings/{s["slug"]}/index.html', html_out)


def build_trust_and_404() -> None:
    about_main = f"""<article class="prose">
<header class="article-head">
<h1>About Drunken Goddess Reflux Guide</h1>
<p class="meta-line"><span>Updated {UPDATED} · Independent fan handbook</span></p>
</header>
<p><strong>Drunken Goddess Reflux Guide</strong> (drunken-goddess-reflux.com) is an independent, unofficial fan handbook for <em>Drunken Goddess Reflux</em>. It is not affiliated with, endorsed by, or connected to WHO YOU, Alliance Arts, or Valve.</p>
<h2>How pages are compiled</h2>
<p>Route steps, card tables, Sin Soul drink unlocks, and ending triggers are compiled from official Steam store materials, launch-build game data, and cross-checked player walkthroughs, then organized into quick-reference tables and single-task pages.</p>
<h2>What this site covers</h2>
<ul>
<li><a href="/endings/">All 11 endings</a> — filterable index plus individual route pages.</li>
<li><a href="/how-to-use-keys/">Keys</a> and <a href="/goddess-fragment-true-ending/">Goddess Fragment true ending</a> progression.</li>
<li><a href="/cards/">All 12 cards</a>, <a href="/drinks/">all 12 drinks with ABV</a>, and <a href="/rules/">all 15 Femme's Deception rules</a>.</li>
<li><a href="/beginner-guide/">Beginner guide</a>, <a href="/strategy/">strategy &amp; Overkill calculator</a>, <a href="/notes/">all 17 bar book notes</a>, <a href="/achievements/">all 35 achievements</a>, and <a href="/platforms/">platforms &amp; demo status</a>.</li>
<li><a href="/characters/">Characters</a>, <a href="/characters/sin-souls/">Sin Souls</a>, and <a href="/characters/cursed-souls/">Cursed Souls</a>.</li>
</ul>
<h2>Corrections and patch updates</h2>
<p>If a patch changes a card threshold, ending trigger, or item requirement, send the page URL and the updated in-game wording through the <a href="/contact/">Contact page</a>.</p>
</article>"""
    write_page(
        "about/index.html",
        page_shell("About | Drunken Goddess Reflux Guide", "About this unofficial Drunken Goddess Reflux guide.", "/about/", "dgr-theme dgr-guide", "", about_main, include_ads=False),
    )

    contact_main = f"""<article class="prose">
<header class="article-head">
<h1>Contact</h1>
<p class="meta-line"><span>Updated {UPDATED}</span></p>
</header>
<p>Email: <a href="mailto:contact@drunken-goddess-reflux.com">contact@drunken-goddess-reflux.com</a></p>
<h2>What to include in a correction</h2>
<ul>
<li>The exact page URL on drunken-goddess-reflux.com.</li>
<li>Which card value, ending trigger, or key step changed in your game build.</li>
<li>Your game version or patch date if shown on the title screen.</li>
</ul>
</article>"""
    write_page(
        "contact/index.html",
        page_shell("Contact | Drunken Goddess Reflux Guide", "How to contact the Drunken Goddess Reflux guide.", "/contact/", "dgr-theme dgr-guide", "", contact_main, include_ads=False),
    )

    privacy_main = f"""<article class="prose">
<header class="article-head">
<h1>Privacy Policy</h1>
<p class="meta-line"><span>Updated {UPDATED}</span></p>
</header>
<p>This site is a static HTML handbook hosted via Cloudflare Pages. Cloudflare may process standard server request logs and may inject Cloudflare Web Analytics (RUM) to measure page performance. We also use self-hosted, privacy-friendly Umami analytics (<code>stats.megabonk.org</code>) without tracking cookies to understand aggregate page views.</p>
<h2>Advertising and cookies</h2>
<p>This site displays third-party advertising scripts to help support hosting and maintenance. Third-party ad providers may use cookies or similar technologies to serve and measure ads. We do not offer account logins on this site.</p>
<h2>Email inquiries</h2>
<p>If you email <a href="mailto:contact@drunken-goddess-reflux.com">contact@drunken-goddess-reflux.com</a>, your message is handled through Gmail solely to reply to your inquiry or apply a guide correction.</p>
</article>"""
    write_page(
        "privacy/index.html",
        page_shell("Privacy Policy | Drunken Goddess Reflux Guide", "How drunken-goddess-reflux.com handles hosting logs, analytics and contact emails.", "/privacy/", "dgr-theme dgr-guide", "", privacy_main, include_ads=False),
    )

    notfound_main = """<article class="prose">
<header class="article-head">
<h1>Page not found</h1>
<p class="meta-line"><span>Error 404</span></p>
</header>
<p>That bar route does not exist or has moved.</p>
<h2>Find a guide</h2>
<div class="related-links">
<a href="/">Guide home <span aria-hidden="true">→</span></a>
<a href="/how-to-use-keys/">How to use the keys <span aria-hidden="true">→</span></a>
<a href="/goddess-fragment-true-ending/">Goddess Fragment &amp; true ending <span aria-hidden="true">→</span></a>
<a href="/endings/">All 11 endings <span aria-hidden="true">→</span></a>
<a href="/cards/">All 12 cards <span aria-hidden="true">→</span></a>
<a href="/characters/">Characters &amp; souls <span aria-hidden="true">→</span></a>
</div>
</article>"""
    write_page(
        "404.html",
        page_shell("Page not found | Drunken Goddess Reflux Guide", "Find your way back to the Drunken Goddess Reflux guides for all 11 endings, keys, the Goddess Fragment, showdown cards and characters.", "/404.html", "dgr-theme dgr-guide", "", notfound_main, noindex=True, include_ads=False),
    )


def sync_404_shell() -> None:
    """Apply the same manifest nav and footer to 404.html (not indexed in pages list)."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import register_page as rp
    m = rp.load(ROOT, "drunken-goddess-reflux")
    p = ROOT / "404.html"
    txt = p.read_text(encoding="utf-8")
    nav = rp.nav_html(m, "")
    import re
    txt = re.sub(r'(<nav class="(?:desktop-nav|mobile-links)"[^>]*>).*?(</nav>)', lambda x: x[1] + nav + x[2], txt, flags=re.S)
    foot = rp.footer_html(m)
    txt = re.sub(r'<footer\b[^>]*>.*?</footer>', foot, txt, flags=re.S)
    rp.write_if_changed(p, txt)


def build_drinks_page() -> str:
    drinks = [
        ("Hellmouth", "base", "Base Pool", "1 ABV", "Available from the start", "—"),
        ("Hellquila", "base", "Base Pool", "5 ABV", "Available from the start", "—"),
        ("Lucifabsinthe", "special", "House Special", "1 ABV", "Buy Prideful Soul I (50 coins)", '<a href="/cards/">Heaven or Hell</a>'),
        ("Belphemead", "special", "House Special", "1 ABV", "Buy Slothful Soul I (50 coins)", '<a href="/cards/">Bell of Confusion</a>'),
        ("Asmoretto", "special", "House Special", "1 ABV", "Buy Lustful Soul I (50 coins, after visiting Femme's room)", '<a href="/cards/">Pukey Kiss</a>'),
        ("Satavodka", "special", "House Special", "5 ABV", "Buy Wrathful Soul I (50 coins)", '<a href="/cards/">Breakthrough</a>'),
        ("Mammotreau", "special", "House Special", "5 ABV", "Buy Greedy Soul I (50 coins)", '<a href="/cards/">Demon\'s Blessing</a>'),
        ("Leviavit", "special", "House Special", "5 ABV", "Buy Envious Soul I (50 coins, after unlocking 4 other House Specials)", '<a href="/cards/">Resetting Shot</a>'),
        ("Beelzebourbon", "special", "House Special", "5 ABV", "Buy Gluttonous Soul I (50 coins)", '<a href="/cards/">Doping</a>'),
        ("Water", "rule", "Special Rule", "−3 ABV", "Water Chaser, Armageddon, or Heaven or Hell card", "Lowers intoxication by 3"),
        ("Hellspirytus", "rule", "Special Rule", "9 ABV", "Hellspirytus, Armageddon, or Heaven or Hell card", "Heavy finisher / 99 ABV base"),
        ("Astaquila", "rule", "Special Rule", "Half her meter at the trigger", "Level 3+ with Goddess Fragment (Straight: ≥50% meter; Strong rate adjusted in Ver. 1.0.2)", "Check your remaining capacity first"),
    ]
    badge_cls = {"base": "b-green", "special": "b-happy", "rule": "b-bad"}
    tr_html = "".join(
        f'<tr data-cat="{cat}"><td><strong>{e(name)}</strong></td>'
        f'<td><span class="badge {badge_cls[cat]}">{e(label)}</span></td>'
        f'<td>{e(abv)}</td><td>{e(unlock)}</td><td>{card}</td></tr>'
        for name, cat, label, abv, unlock, card in drinks
    )
    script = """<script>
(function(){
  var q = document.getElementById('drink-search');
  var btns = Array.prototype.slice.call(document.querySelectorAll('.filter-btn[data-filter]'));
  var rows = Array.prototype.slice.call(document.querySelectorAll('#drinks-table tbody tr'));
  var count = document.getElementById('drink-count');
  var active = 'all';
  function apply(){
    var term = q ? q.value.trim().toLowerCase() : '';
    var shown = 0;
    rows.forEach(function(r){
      var ok = (active === 'all' || r.getAttribute('data-cat') === active) && (!term || r.textContent.toLowerCase().indexOf(term) !== -1);
      r.hidden = !ok;
      if(ok) shown++;
    });
    if(count) count.textContent = shown + ' / ' + rows.length + ' drinks';
  }
  if(q) q.addEventListener('input', apply);
  btns.forEach(function(b){
    b.addEventListener('click', function(){
      active = b.getAttribute('data-filter');
      btns.forEach(function(x){ x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
      apply();
    });
  });
})();
</script>
"""
    main = f"""<article class="prose wide">
<header class="article-head">
<h1>All 12 Drinks in Drunken Goddess Reflux: ABV &amp; Unlocks</h1>
<p class="meta-line"><span>Drunken Goddess Reflux Guide · Updated 2026-12-21 · Ver. 1.0.2</span><span class="badge b-green">12 Drinks</span></p>
<div class="answer-box"><p><strong>Complete drink list:</strong> Every showdown draws from 2 base drinks (1 &amp; 5 ABV), 7 House Specials unlocked via <a href="/characters/sin-souls/">Sin Souls</a> (50 coins each), and 3 rule-based drinks (<strong>Water −3 ABV</strong>, <strong>Hellspirytus 9 ABV</strong>, and <a href="#astaquila">Astaquila</a>). Need Pukey Kiss? Jump to <a href="#asmoretto">Asmoretto unlock steps</a>.</p></div>
</header>
<h2 style="margin-top:.3em">Drinks &amp; ABV database</h2>
<div class="filter-bar" role="search">
<label for="drink-search" class="note" style="position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0)">Filter drinks</label>
<input id="drink-search" class="filter-input" type="search" placeholder="Filter by drink name, Sin Soul, ABV or card..." autocomplete="off">
<div class="filter-pills" role="group" aria-label="Filter by drink category">
<button type="button" class="filter-btn" data-filter="all" aria-pressed="true">All (12)</button>
<button type="button" class="filter-btn" data-filter="base" aria-pressed="false">Base (2)</button>
<button type="button" class="filter-btn" data-filter="special" aria-pressed="false">House Specials (7)</button>
<button type="button" class="filter-btn" data-filter="rule" aria-pressed="false">Special Rules (3)</button>
</div>
<span id="drink-count" class="filter-count">12 / 12 drinks</span>
</div>
<div class="scroll"><table id="drinks-table">
<thead><tr><th>Drink</th><th>Category</th><th>ABV</th><th>How to unlock</th><th>Card / Effect</th></tr></thead>
<tbody>{tr_html}</tbody>
</table></div>
{fig_html("/assets/frames/showdown-bottles.webp", 959, 540, "In-game Level 1 Round 1 showdown showing three liquor bottles labeled 5, 1, and 1 ABV with Challenge Bonus and House Special panel", "Showdown bottle selection displaying ABV values and House Special bonus tracking.")}
<h2 id="asmoretto">How to unlock &amp; roll Asmoretto (Pukey Kiss)</h2>
<p><strong>Asmoretto (1 ABV)</strong> never spawns until you unlock <strong>Lustful Soul I</strong>, and Lustful Soul I only appears in bar exploration after you visit Femme's room once:</p>
<ol>
<li>Win a Level 3+ showdown by <strong>Overkill (+10 over Femme's cap)</strong> and enter Femme's private room once (stop after 1 visit so you do not trigger <a href="/endings/lussuria/">Lussuria</a> on visit 3).</li>
<li>During bar exploration, spend <strong>50 coins</strong> on <strong>Lustful Soul I</strong>. This permanently adds Asmoretto to the bar's House Special pool.</li>
<li>In your next showdown, use your <strong>free first Change</strong> before locking the bottles to fish for Asmoretto, drink it to draw <a href="/cards/">Pukey Kiss</a>, play Pukey Kiss, and win that round for the <a href="/goddess-fragment-true-ending/">Goddess Fragment</a>.</li>
</ol>
<h2 id="astaquila">Can you survive Astaquila?</h2>
<p>Subtract your current intoxication from your limit. With no other effects, the glass must be <strong>strictly smaller</strong> than that gap because hitting your cap exactly counts as a loss. Use the <a href="/strategy/#calculator">interactive Astaquila &amp; Overkill calculator</a> for exact live numbers, or check these common Level 3–4 scenarios:</p>
<div class="scroll"><table>
<thead><tr><th>Femme Current Meter</th><th>Astaquila Glass ABV</th><th>YOU Cap / Current</th><th>Can You Survive?</th></tr></thead>
<tbody>
<tr><td>40 / 78 (Lv 3 R3)</td><td>20 ABV</td><td>24 cap · 3 cur (21 room)</td><td><span class="badge b-green">Safe (23/24)</span></td></tr>
<tr><td>40 / 78 (Lv 3 R3)</td><td>20 ABV</td><td>24 cap · 4 cur (20 room)</td><td><span class="badge b-bad">Lethal (24/24 exact hit)</span></td></tr>
<tr><td>60 / 108 (Lv 4 R1)</td><td>30 ABV</td><td>30 cap · 0 cur (30 room)</td><td><span class="badge b-bad">Lethal (needs Demon's Liver or higher cap)</span></td></tr>
</tbody></table></div>
<h3>Key drinks for routes and achievements</h3>
<ul>
<li><strong>Asmoretto (1 ABV):</strong> Unlocks <a href="/cards/">Pukey Kiss</a>, required for the <a href="/goddess-fragment-true-ending/">Goddess Fragment true ending</a>. Requires visiting Femme's room before Lustful Soul I appears.</li>
<li><strong>Mammotreau (5 ABV) + Hellspirytus (9 ABV):</strong> Mammotreau grants <strong>Demon's Blessing</strong>; stacking two ×5 Demon's Blessing cards onto a high-ABV glass is the standard setup for the <a href="/achievements/">99 ABV achievement</a>.</li>
<li><strong>Astaquila:</strong> Get the <a href="/goddess-fragment-true-ending/">Goddess Fragment</a> first. From Level 3 onward, Femme can roll this rule once her meter is at least half full on Straight (Ver. 1.0.2 adjusted Astaquila's appearance rate under Strong difficulty, so keep a 200-coin reroll buffer if your headroom is tight). If she has 40/78 when it triggers, her meter drops to 20 and the glass is worth 20 ABV. For the <a href="/achievements/">Astaquila achievement</a>, you must drink the Astaquila glass yourself while surviving or clearing the round.</li>
</ul>
</article>"""
    return page_shell(
        title="All 12 Drinks in Drunken Goddess Reflux: ABV & Unlocks",
        desc="Complete list of all 12 drinks in Drunken Goddess Reflux with exact ABV values, Sin Soul unlock prerequisites, and linked cards.",
        rel_url="/drinks/",
        body_cls="dgr-theme dgr-guide",
        data_format="database",
        main_html=main,
        extra_script=script,
    )


def build_beginner_guide_page() -> str:
    main = f"""<article class="prose">
<header class="article-head">
<h1>Drunken Goddess Reflux Beginner Guide: Rules, Candles, Overkill &amp; Saving</h1>
<p class="meta-line"><span>Drunken Goddess Reflux Guide · Updated 2026-12-15 · Steam PC</span><span class="badge b-green">Starter Handbook</span></p>
<div class="answer-box">
<p><strong>First 30 minutes (5 steps):</strong></p>
<ol style="margin:.25em 0 0;font-size:.93rem">
<li>Accept early losses — permanent <strong>Player Level</strong> unlocks <strong>Candles</strong> at Lv 3, 6 &amp; 10.</li>
<li>Win 3 rounds on Lv 1 (<strong>Silver Key</strong>) and 3 on Lv 2 (<strong>Golden Key</strong>).</li>
<li>Explore between duels for 50-coin <a href="/characters/sin-souls/">Sin Souls</a> and the <a href="/notes/">Black Bunny notes</a>.</li>
<li>Score a Lv 3+ <strong>Overkill</strong> (+10) win to unlock Femme's room and <strong>Lustful Soul I</strong>.</li>
<li>Exit only during bar exploration so autosave writes cleanly.</li>
</ol>
</div>
</header>
<h2 id="tie">What counts as a win or a tie?</h2>
<p>Each match pits you against <a href="/characters/femme-soule/">Femme Soule</a> in shot-glass roulette. Shot glasses look identical on the mat but carry different ABV values (from −3 Water to 9 Hellspirytus — see <a href="/drinks/">all 12 drinks</a>). <strong>Hitting the limit exactly counts.</strong> You win if only Femme reaches or exceeds her limit. You lose if only you do. If both of you reach your limits on the same toast, it’s a draw. Replay the round.</p>
<p>In the 5 / 1 / 1 deal below, imagine YOU is at 14/19 instead of 1/19, with Femme still at 5/6. If you take 5 and she takes 1, both meters fill. Take 1 and leave her either remaining glass, and you win under normal rules.</p>
{fig_html("/assets/frames/showdown-bottles.webp", 959, 540, "In-game Level 1 Round 1 showdown showing three bottles labeled 5, 1, and 1 ABV with the FAM vs YOU scoreboard", "Read the FAM / YOU scoreboard on the right before committing a card or taking a shot.", eager=True)}
<h2 id="coins">When should you spend coins?</h2>
<p>Look at all three drinks before you lock in. Your first <strong>Change</strong> each turn is free. If all three would fill your meter, use it. Once the glasses shuffle, play <a href="/cards/#card-level">Check</a> before picking a glass.</p>
<p>Wins, draws and discarded overflow cards earn coins. Overkill pays a bonus. Keep 50 coins for a <a href="/characters/sin-souls/">Sin Soul</a> you want. Changing Femme’s rule costs coins even if you skipped the free drink change. See the <a href="https://steamcommunity.com/app/4150720/discussions/0/564801369037611572/">developer’s strategy guide</a> for payout rules.</p>
<h2 id="rounds">How many rounds are in Level 3?</h2>
<p>Win <strong>three rounds</strong> to get both keys back. A turn is one deal of glasses, so you can see Turn 4 while still in Round 1. The full story takes 12 wins across four levels if you take the Level 4 route.</p>
<div class="scroll"><table>
<caption>Femme’s maximum intoxication in rounds 1 / 2 / 3</caption>
<thead><tr><th>Level</th><th>Straight</th><th>Strong</th></tr></thead>
<tbody>
<tr><th>1</th><td>6 / 12 / 18</td><td>9 / 18 / 27</td></tr>
<tr><th>2</th><td>36 / 42 / 48</td><td>54 / 63 / 72</td></tr>
<tr><th>3</th><td>66 / 72 / 78</td><td>99 / 108 / 117</td></tr>
<tr><th>4</th><td>108 / 138 / 168</td><td>162 / 207 / 252</td></tr>
</tbody></table></div>
<p>For example, in Level 3, Round 3 on Straight, aim for <strong>88</strong> for Overkill (78 + 10). On Strong the same target is <strong>127</strong> (117 + 10). After the third win, <a href="/how-to-use-keys/">talk to Femme at the stool</a> to choose your route.</p>
<p>Round limits checked December 12 against WikiTactics and All Things How.</p>
<h2 id="levels">Player Level and Candles (lives)</h2>
<ul>
<li><strong>Permanent progression:</strong> Your Player Level bar fills from cumulative intoxication across every run and never resets, even on a Game Over or New Game. Leveling up raises max tolerance, hand size, and unlocks Candles.</li>
<li><strong>Candle milestones:</strong> You start with <strong>0 candles</strong>. Unlock your <strong>1st Candle at Player Level 3</strong>, <strong>2nd at Level 6</strong>, and <strong>3rd at Level 10</strong>.</li>
<li><strong>Starting hand:</strong> At Player Level 6 you start each match with one card. At 15 you start with two. These are player milestones, separate from the four story levels.</li>
<li><strong>What happens on a loss:</strong> Losing with a candle remaining consumes 1 candle and sends you to the <strong>restroom</strong> (where <a href="/characters/cursed-souls/">Cursed Souls</a> spawn at the mirror). Losing with 0 candles triggers the <a href="/endings/perdition/">Perdition</a> Game Over.</li>
</ul>
{fig_html("/assets/frames/overkill-bonus.webp", 959, 540, "In-game Overkill Bonus banner with Femme at 121/78 intoxication and red candles burning on the bar counter", "Finishing 10+ over Femme's limit triggers Overkill Bonus and opens Femme's private room on Level 3+.")}
<h3>What changes at Player Level 18?</h3>
<p>At Level 18 your base limit rises from 31 to <strong>32</strong>. You can hold six cards and have three candles. To hold a seventh card, reach Level 20. The hand column shows capacity, so you still start with just two cards.</p>
<details><summary>Show Player Levels 1–20 and XP for both difficulties</summary>
<div class="scroll"><table>
<thead><tr><th>Level</th><th>XP (Straight / Strong)</th><th>Limit</th><th>Hand</th><th>Candles</th></tr></thead>
<tbody><tr><th scope="row">1</th><td>0 / 0</td><td>15</td><td>2</td><td>0</td></tr>
<tr><th scope="row">2</th><td>30 / 33</td><td>16</td><td>3</td><td>0</td></tr>
<tr><th scope="row">3</th><td>33 / 38</td><td>17</td><td>3</td><td>1</td></tr>
<tr><th scope="row">4</th><td>37 / 44</td><td>18</td><td>3</td><td>1</td></tr>
<tr><th scope="row">5</th><td>41 / 50</td><td>19</td><td>3</td><td>1</td></tr>
<tr><th scope="row">6</th><td>45 / 57</td><td>20</td><td>4</td><td>2</td></tr>
<tr><th scope="row">7</th><td>50 / 64</td><td>21</td><td>4</td><td>2</td></tr>
<tr><th scope="row">8</th><td>54 / 71</td><td>22</td><td>4</td><td>2</td></tr>
<tr><th scope="row">9</th><td>59 / 79</td><td>23</td><td>4</td><td>2</td></tr>
<tr><th scope="row">10</th><td>64 / 87</td><td>24</td><td>4</td><td>3</td></tr>
<tr><th scope="row">11</th><td>69 / 96</td><td>25</td><td>5</td><td>3</td></tr>
<tr><th scope="row">12</th><td>75 / 105</td><td>26</td><td>5</td><td>3</td></tr>
<tr><th scope="row">13</th><td>80 / 114</td><td>27</td><td>5</td><td>3</td></tr>
<tr><th scope="row">14</th><td>86 / 124</td><td>28</td><td>5</td><td>3</td></tr>
<tr><th scope="row">15</th><td>92 / 134</td><td>29</td><td>5</td><td>3</td></tr>
<tr><th scope="row">16</th><td>98 / 145</td><td>30</td><td>6</td><td>3</td></tr>
<tr><th scope="row">17</th><td>105 / 156</td><td>31</td><td>6</td><td>3</td></tr>
<tr><th scope="row">18</th><td>111 / 167</td><td>32</td><td>6</td><td>3</td></tr>
<tr><th scope="row">19</th><td>118 / 179</td><td>33</td><td>6</td><td>3</td></tr>
<tr><th scope="row">20</th><td>125 / 191</td><td>34</td><td>7</td><td>3</td></tr></tbody></table></div>
<p>Base values before card effects, checked December 13 against WikiTactics and Wikily. Read the two XP numbers separately for your difficulty.</p></details>
<h2 id="overkill">How Overkill and Femme's room work</h2>
<p>An <strong>Overkill</strong> occurs when either side finishes <strong>10 or more points above their maximum intoxication</strong>:</p>
<ul>
<li><strong>Overkill Win (Level 3+):</strong> Triggers the One-Night event and lets you wake up in Femme's private room — required to unlock <strong>Lustful Soul I</strong> (<a href="/drinks/">Asmoretto</a>), inspect the 1st painting for <a href="/endings/pandoras-box/">Pandora's Box</a>, and progress toward <a href="/endings/lussuria/">Lussuria</a>.</li>
<li><strong>Overkill Loss:</strong> Going 10+ over your own cap while surviving with a candle opens the path to <a href="/endings/darling-died/">Darling Died</a> if you fall on the way back up the restroom stairs.</li>
</ul>
<h2 id="difficulty">Straight vs Strong difficulty &amp; avoiding softlocks</h2>
<ul>
<li><strong>Straight (Normal) vs Strong (Hard):</strong> Strong increases Femme's intoxication cap by <strong>1.5×</strong> (for example, Level 3 Round 3 rises from 78 to 117 and Round 99 rises from 258 to 387) and raises the required intoxication to play Drunken Deception cards. <strong>No ending or Steam achievement requires Strong</strong>, so clear story routes and achievements on Straight first.</li>
<li><strong>Keys swallowed in Level 3:</strong> Femme swallowing both keys at the start of Level 3 is scripted, not a bug. Win three rounds on Level 3 to get both keys back.</li>
<li><strong>Save backup before extreme stunts:</strong> Before deliberately drinking a 99 ABV glass or testing death states for achievements, copy your <code>*.sav</code> files (see below) so an autosave on collapse cannot trap your active run.</li>
<li><strong>Watch Femme's rule changes:</strong> Every three glasses she drinks, she introduces one of <a href="/rules/">15 Femme's Deception rules</a>. Keep 200–300 coins ready on Levels 3–4 to swap lethal rules like Last Call or Demon's Decree.</li>
</ul>
<h2 id="save">Story Levels, length &amp; how to save</h2>
<ul>
<li><strong>Story structure:</strong> Levels 1–3 cover the <a href="/how-to-use-keys/">Silver and Golden Keys</a>; Level 4 leads to <a href="/goddess-fragment-true-ending/">Goddess Regained</a> or <a href="/endings/paradise-lost/">Paradise Lost</a>; choose <strong>Keep Toasting</strong> for Paradise Lost to unlock Level 5 (<a href="/endings/a-toast-to-hell/">99 Showdowns in Hell</a>) on the title screen.</li>
<li><strong>Game length:</strong> A single story clear takes roughly 1–2 hours; completing all 11 endings, 35 achievements, and 99 Showdowns takes significantly longer.</li>
<li><strong>How saving works:</strong> There is no manual save button. The game <strong>autosaves between duels</strong> during bar exploration (quitting mid-duel discards the active round). Player Level, coins, and achievements persist across New Game resets.</li>
<li><strong>Windows save file location:</strong> <code>%USERPROFILE%\\AppData\\LocalLow\\AllianceArts\\PUKEY_GODDESS_SHOT_TRICK</code> — close the game and copy the <code>*.sav</code> files to a separate folder before branching. Keep the originals in place. <a href="https://steamdb.info/app/4150720/ufs/">Steam Cloud file list</a>.</li>
<li><strong>Steam Deck / Linux (Proton) save path:</strong> <code>~/.local/share/Steam/steamapps/compatdata/4150720/pfx/drive_c/users/steamuser/AppData/LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK</code>.</li>
<li><strong>Restoring a backup without Steam Cloud overwrite:</strong> Right-click the game in Steam → <strong>Properties → General</strong>, temporarily disable Steam Cloud, replace the <code>*.sav</code> files, launch once to confirm your progress, then re-enable Steam Cloud.</li>
</ul>
{fig_html("/assets/frames/title-menu-v100.webp", 959, 540, "In-game Ver. 1.0.0 title menu displaying New Game, Continue, 99 Showdowns in Hell, Settings, and Delete Save Data", "Use Continue on the title screen to resume from your last between-duel autosave.")}
</article>"""
    return page_shell(
        title="Drunken Goddess Reflux Beginner Guide: Rules & Saving",
        desc="How to play Drunken Goddess Reflux: first 30 minutes, permanent Player Level, candles at Level 3/6/10, Overkill room access and save file location.",
        rel_url="/beginner-guide/",
        body_cls="dgr-theme dgr-guide",
        data_format="beginner",
        main_html=main,
    )


def build_achievements_page() -> str:
    rows = [
        # Steam TROPHY_01 through TROPHY_35, in API order.
        ("First Toast", "story", "Story", "Start a new game and share your opening toast with Femme Soule."),
        ("Pukey", "duels", "Duels", "Win a drinking showdown by pushing Femme Soule past her intoxication cap."),
        ("Drunken Deception", "duels", "Duels", "Play any Drunken Deception card during a showdown."),
        ("Water", "drinks", "Drinks", "Experience Femme applying the Water Chaser or Armageddon rule and drink Water (−3 ABV)."),
        ("PERDITION", "endings", "Endings", 'Lose a showdown with 0 candles left (<a href="/endings/perdition/">Route</a>).'),
        ("LUSSURIA", "endings", "Endings", 'Visit Femme\'s room a third time after Overkill wins (<a href="/endings/lussuria/">Route</a>).'),
        ("RIVEDER LE STELLE", "endings", "Endings", 'Open the door with both keys before collecting all 3 Cursed Souls (<a href="/endings/riveder-le-stelle/">Route</a>).'),
        ("I'm In", "endings", "Endings", 'Reach the COCYTUS ending: open the door with both keys while holding all 3 Cursed Souls (<a href="/endings/cocytus/">Route</a>).'),
        ("DARLING DIED", "endings", "Endings", 'Lose by Overkill with a candle left and fall on the stairs returning to the bar (<a href="/endings/darling-died/">Route</a>).'),
        ("SELF-POLLUTION", "endings", "Endings", 'Use Cool Off repeatedly until max intoxication drops to 0 before glass selection (<a href="/endings/self-pollution/">Route</a>).'),
        ("PANDORA'S BOX", "endings", "Endings", 'Inspect all 3 paintings in order: Room → Restroom → Bar armor (<a href="/endings/pandoras-box/">Route</a>).'),
        ("BEHOLD, HELL IS WITHIN YOU", "endings", "Endings", 'At the Level 3 stool, try to close Hell without the fragment or choose "Fear the pain of reality" (<a href="/endings/behold-hell-is-within-you/">Route</a>).'),
        ("GODDESS REGAINED", "endings", "Endings", 'Complete Level 4 with the Goddess Fragment and pick "Close Hell" (<a href="/endings/goddess-regained/">Route</a>).'),
        ("PARADISE LOST", "endings", "Endings", 'Pick "Keep Toasting" at the final glass in Level 4 and confirm (<a href="/endings/paradise-lost/">Route</a>).'),
        ("Lucifabsinthe", "drinks", "Drinks", 'Buy Prideful Soul I (50 coins) during bar exploration to unlock <a href="/drinks/">Lucifabsinthe</a>, then drink it in a showdown.'),
        ("Mammotreau", "drinks", "Drinks", 'Buy Greedy Soul I (50 coins) during bar exploration to unlock <a href="/drinks/">Mammotreau</a>, then drink it in a showdown.'),
        ("Asmoretto", "drinks", "Drinks", 'Visit Femme\'s room via Level 3+ Overkill, then buy Lustful Soul I (50 coins) to unlock <a href="/drinks/">Asmoretto</a>, then drink it in a showdown.'),
        ("Leviavit", "drinks", "Drinks", 'Unlock 4 other House Specials, then buy Envious Soul I (50 coins) to unlock <a href="/drinks/">Leviavit</a>, then drink it in a showdown.'),
        ("Beelzebourbon", "drinks", "Drinks", 'Buy Gluttonous Soul I (50 coins) during bar exploration to unlock <a href="/drinks/">Beelzebourbon</a>, then drink it in a showdown.'),
        ("Satavodka", "drinks", "Drinks", 'Buy Wrathful Soul I (50 coins) during bar exploration to unlock <a href="/drinks/">Satavodka</a>, then drink it in a showdown.'),
        ("Belphemead", "drinks", "Drinks", 'Buy Slothful Soul I (50 coins) during bar exploration to unlock <a href="/drinks/">Belphemead</a>, then drink it in a showdown.'),
        ("Hellspirytus", "drinks", "Drinks", "Experience the Hellspirytus or Armageddon rule and drink Hellspirytus (9 ABV)."),
        ("Astaquila", "drinks", "Drinks", 'Get the Goddess Fragment. From Level 3, wait for Femme to reach half her limit and roll the <a href="/drinks/">Astaquila rule</a>. Drink the glass yourself.'),
        ("Engagement Shot", "story", "Story", "Clear the Paradise Lost ending to unlock and launch Level 5 (99 Showdowns in Hell) from the title screen."),
        ("Bad Buzz", "duels", "Duels", "Receive a Bad Buzz card into your hand under Femme's Hangover rule."),
        ("Pukey Kiss", "duels", "Duels", 'Play the <a href="/cards/">Pukey Kiss</a> card (unlocked by drinking Asmoretto).'),
        ("One-Night Stand", "secrets", "Secrets", "Score an Overkill win (10+ over Femme's max intoxication) on Level 3+ to wake up in Femme's room."),
        ("99", "secrets", "Secrets", "Upgrade Demon's Blessing with Greedy Souls II–IV (×5) and stack two ×5 cards onto one glass (×25) to cap it at 99 ABV."),
        ("Silver Key", "secrets", "Secrets", 'Win 3 matches on Level 1 and claim the Silver Key from the wall mirror (<a href="/how-to-use-keys/">Keys guide</a>).'),
        ("Golden Key", "secrets", "Secrets", "Win 3 matches on Level 2 and claim the Golden Key from the wall mirror."),
        ("Goddess Fragment", "secrets", "Secrets", 'Win a showdown after drinking Asmoretto and using Pukey Kiss (<a href="/goddess-fragment-true-ending/">Full route</a>).'),
        ("Bunny", "secrets", "Secrets", "Inspect a Black Bunny while exploring for 50 coins. Story mode can also award a note."),
        ("COCYTUS", "duels", "Duels", "Lose a showdown with a candle left and wake up in the restroom. For the door ending, see #08."),
        ("DELIRIUM", "story", "Story", 'Win 3 matches on Level 3, hold the Goddess Fragment, sit at the stool, select "I want to close Hell", and choose "Swallow the pain of reality".'),
        ("Flat Broke", "secrets", "Secrets", "Spend down to 0 coins during a run."),
    ]
    badge_cls = {"story": "b-green", "duels": "b-green", "drinks": "b-happy", "secrets": "b-bad", "endings": "b-true"}
    tr_html = "".join(
        f'<tr data-cat="{cat}"><td>{idx}</td><td><strong>{e(name)}</strong></td>'
        f'<td><span class="badge {badge_cls[cat]}">{e(label)}</span></td>'
        f'<td>{how}</td></tr>'
        for idx, (name, cat, label, how) in enumerate(rows, 1)
    )
    script = """<script>
(function(){
  var q = document.getElementById('ach-search');
  var btns = Array.prototype.slice.call(document.querySelectorAll('.filter-btn[data-filter]'));
  var rows = Array.prototype.slice.call(document.querySelectorAll('#ach-table tbody tr'));
  var count = document.getElementById('ach-count');
  var active = 'all';
  function apply(){
    var term = q ? q.value.trim().toLowerCase() : '';
    var shown = 0;
    rows.forEach(function(r){
      var ok = (active === 'all' || r.getAttribute('data-cat') === active) && (!term || r.textContent.toLowerCase().indexOf(term) !== -1);
      r.hidden = !ok;
      if(ok) shown++;
    });
    if(count) count.textContent = shown + ' / ' + rows.length + ' achievements';
  }
  if(q) q.addEventListener('input', apply);
  btns.forEach(function(b){
    b.addEventListener('click', function(){
      active = b.getAttribute('data-filter');
      btns.forEach(function(x){ x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
      apply();
    });
  });
})();
</script>
"""
    main = f"""<article class="prose wide">
<header class="article-head">
<h1>Drunken Goddess Reflux Achievements Guide (All 35)</h1>
<p class="meta-line"><span>Drunken Goddess Reflux Guide · Updated 2026-12-13 · Steam PC</span><span class="badge b-true">35 Achievements</span></p>
<div class="answer-box"><p><strong>Complete 35-achievement checklist:</strong> Every Steam achievement listed individually across 5 categories — 3 Story, 5 Duels &amp; Cards, 10 Drinks, 7 Keys/Secrets (including <strong>99 ABV</strong> and <strong>Bunny</strong>), and 10 Hidden Endings. <a href="/notes/">Track Black Bunny notes separately</a>.</p>
<p><strong>Looking for I'm In?</strong> Open the door with both keys and all three Cursed Souls for #08. Waking up in the restroom gives #33, COCYTUS. You can have #33 and still be missing #08.</p></div>
</header>
<h2 style="margin-top:.3em">All 35 achievements table</h2>
<div class="filter-bar" role="search">
<label for="ach-search" class="note" style="position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0)">Search achievements</label>
<input id="ach-search" class="filter-input" type="search" placeholder="Search by achievement name (e.g. I'm In, Bunny, Delirium)..." autocomplete="off">
<div class="filter-pills" role="group" aria-label="Filter by achievement group">
<button type="button" class="filter-btn" data-filter="all" aria-pressed="true">All (35)</button>
<button type="button" class="filter-btn" data-filter="story" aria-pressed="false">Story (3)</button>
<button type="button" class="filter-btn" data-filter="duels" aria-pressed="false">Duels (5)</button>
<button type="button" class="filter-btn" data-filter="drinks" aria-pressed="false">Drinks (10)</button>
<button type="button" class="filter-btn" data-filter="secrets" aria-pressed="false">Secrets (7)</button>
<button type="button" class="filter-btn" data-filter="endings" aria-pressed="false">Endings (10)</button>
</div>
<span id="ach-count" class="filter-count">35 / 35 achievements</span>
</div>
<div class="scroll"><table id="ach-table">
<thead><tr><th>#</th><th>Achievement</th><th>Category</th><th>How to unlock</th></tr></thead>
<tbody>{tr_html}</tbody>
</table></div>
{fig_html("/assets/frames/overkill-bonus.webp", 959, 540, "In-game Overkill Bonus screen with Femme Soule at 121/78 intoxication and 687 coins", "High-intoxication rounds unlock max-tier Demon's Blessing multipliers for 99 ABV and Overkill milestones.")}
<h2>How to get the "99" (99 ABV) achievement</h2>
<ol>
<li>Unlock Mammotreau via <strong>Greedy Soul I</strong>, then collect <strong>Greedy Souls II, III, and IV</strong> during bar explorations to upgrade <a href="/cards/">Demon's Blessing</a> up to its <strong>×5</strong> max multiplier.</li>
<li>Build up your own intoxication during a showdown so the highest Demon's Blessing tier activates.</li>
<li>Pick a solid-ABV glass (such as 5 ABV or 9 ABV <a href="/drinks/">Hellspirytus</a>) and play <strong>two Demon's Blessing cards</strong> on the same glass (×5 × 5 = <strong>×25</strong>), capping the glass at <strong>99 ABV</strong>.</li>
</ol>
<p>Checked December 12 against the <a href="https://steamcommunity.com/stats/4150720/achievements/">Steam list</a> and <a href="https://wikily.gg/drunken-goddess-reflux/achievements">Wikily unlock conditions</a>. The 14 hidden entries are #05–14 and #29–32.</p>
<h2 id="bunny">How to find the Black Bunny</h2>
<p>Between matches, scan the bar corners and Femme's private room for a small dark plush bunny. Walk up and interact (<code>E</code>) to unlock its hidden achievement, claim <strong>50 coins</strong> and check the bar book for a new note. Use the <a href="/notes/">17-entry checklist</a> to track the bunny drops and paintings separately.</p>
</article>"""
    return page_shell(
        title="Drunken Goddess Reflux Achievements Guide (All 35)",
        desc="Complete 35-item Steam achievements checklist for Drunken Goddess Reflux, including 99 ABV double Demon's Blessing and Black Bunny.",
        rel_url="/achievements/",
        body_cls="dgr-theme dgr-guide",
        data_format="database",
        main_html=main,
        extra_script=script,
    )


def build_notes_page() -> str:
    entries = [
        ("Someone’s Notes", "The writer and the reader"),
        ("Paintings", "Which pictures to inspect"),
        ("Femme Soule’s Secret", "The room behind the counter"),
        ("Bunny", "The small visitor in the bar"),
        ("Souls", "Why visitors come here"),
        ("Goddess Fragment", "Femme’s hidden power"),
        ("Femme Soule", "The bartender’s role"),
        ("Hell", "Why leaving is difficult"),
        ("Darling", "Who Femme is looking for"),
        ("The Restroom", "The stairs behind the bar"),
        ("The Door", "The two metals on the lock"),
        ("Cursed Soul", "The price of the mirror’s power"),
        ("Pandemonium", "What the bar’s name means"),
        ("Key", "Two keys versus three"),
        ("The Demon of Drink", "Femme’s room"),
        ("Decay", "Restroom"),
        ("Goddess of Fertility", "Bar, next to the armor"),
    ]
    rows = []
    for i, (name, hint) in enumerate(entries, 1):
        group = "Bunny" if i <= 14 else "Painting"
        rows.append(f'<label data-kind="{group}"><input type="checkbox"><span><small>{group} {i if i <= 14 else i-14}</small><strong>{e(name)}</strong>{e(hint)}</span></label>')
    style = """<style>
.note-tools{display:flex;gap:.65rem;flex-wrap:wrap;align-items:center;margin:1rem 0}
.note-tools input,.note-tools select,.note-tools button{color:#fff;background:#291329;border:1px solid #ab668d;border-radius:8px;padding:.7rem;font:inherit;min-width:0;max-width:100%}
.note-tools input{flex:1 1 14rem}
.note-tools button,.note-grid label{cursor:pointer}
.note-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,255px),1fr));gap:.65rem}
.note-grid label:not([hidden]){display:flex;align-items:flex-start;gap:.75rem;padding:.9rem;background:#221125;border:1px solid #60314f;border-radius:10px;font-size:.94rem}
.note-grid input{accent-color:#34e88a;width:20px;height:20px;flex-shrink:0}
.note-grid strong,.note-grid small{display:block}
.note-grid small{color:#ff8fbc;font-weight:bold}
.note-grid label:has(:checked){border-color:#34e88a;background:#122b29}
#note-count{color:#69f3b1;font-weight:700}
</style>"""
    main = f"""<article class="prose wide"><header class="article-head">
<h1>Drunken Goddess Reflux Notes Checklist</h1>
<p class="meta-line">Updated 2026-12-13 · Steam PC · Contains spoilers</p>
<div class="answer-box"><p>Open the book on the bar table and compare its <strong>17 entries</strong> with the list below. Look for black bunnies in story mode for 14 notes. The last three come from <a href="#paintings">paintings</a>. If you only get coins in 99 Showdowns in Hell, switch back to story mode.</p></div></header>
<h2>Which notes are you missing?</h2>
<p>Tick the entries you have, then select Missing. The numbers follow the book list. Checks stay on this page only. Reloading can clear them.</p>
<div class="note-tools">
<input id="note-search" type="search" aria-label="Search notes and hints" placeholder="Search titles or hints">
<select id="note-kind" aria-label="Show notes"><option value="">All entries</option><option>Bunny</option><option>Painting</option><option>Missing</option></select>
<button type="button" id="note-sort">Sort A–Z</button>
</div>
<p role="status" id="note-count">0 of 17 checked · 17 shown</p>
<div class="note-grid">{"".join(rows)}</div>
<h2 id="bunny">Why did the bunny only give coins?</h2>
<p>A bunny can give 50 coins without adding a new note. Inspect it when you see it during exploration. It costs no search. Compare the book with the checklist after each visit. The <a href="/achievements/#bunny">Bunny achievement</a> only tracks finding a bunny, so you can have that achievement with gaps in your book.</p>
<h2 id="paintings">Where are the three paintings?</h2>
<p>Inspect the panels in order. Save the last one for a run where you want <a href="/endings/pandoras-box/">Pandora’s Box</a>. Confirming it can end the run.</p>
{fig_html("/assets/frames/pandora-painting-1.webp",959,540,"First panel in Femme’s private room","1. Win by Overkill on Level 3 or later and inspect the painting in Femme’s room before leaving.")}
{fig_html("/assets/frames/pandora-painting-2.webp",959,540,"Second triptych panel inside the restroom","2. Lose with a candle left to reach the restroom. Look for the second panel there.")}
{fig_html("/assets/frames/pandora-painting-3.webp",960,540,"Third triptych panel near the armor in the main bar","3. Return to the bar and examine the panel beside the suit of armor.")}
<h2>Why do some lists count 19?</h2>
<p>Two more messages appear around your first room visit. Check the table in Femme’s room for her personal note and watch for the Lustful Soul unlock notice. Counting those messages separately gives 19. Once you have all 14 bunny entries, look for missing panels instead.</p>
<p>Book titles and the two extra messages were checked December 13 against <a href="https://wikily.gg/drunken-goddess-reflux/notes">Wikily</a> and the <a href="https://drunkengoddessrefluxwiki.com/notes">Pandemonium archive</a>.</p>
</article>"""
    script = """<script>
(() => {
  const grid = document.querySelector('.note-grid');
  const rows = Array.from(grid.children);
  const search = document.querySelector('#note-search');
  const kind = document.querySelector('#note-kind');
  const sort = document.querySelector('#note-sort');
  let az = false;
  function update() {
    let checked = 0, shown = 0;
    for (const row of rows) {
      const done = row.querySelector('input').checked;
      if (done) checked++;
      const match = kind.value === 'Missing' ? !done : !kind.value || row.dataset.kind === kind.value;
      row.hidden = !match || !row.textContent.toLowerCase().includes(search.value.trim().toLowerCase());
      if (!row.hidden) shown++;
    }
    document.querySelector('#note-count').textContent = checked + ' of 17 checked · ' + shown + ' shown' + (shown ? '' : ' — clear the search or change the filter');
  }
  sort.onclick = () => {
    az = !az;
    const title = row => row.querySelector('strong').textContent;
    const ordered = az ? rows.slice().sort((a,b) => title(a).localeCompare(title(b),'en')) : rows;
    grid.append(...ordered);
    sort.textContent = az ? 'Book order' : 'Sort A–Z';
  };
  grid.onchange = kind.onchange = search.oninput = update;
  update();
})();
</script>"""
    return page_shell("Drunken Goddess Reflux Notes: All 17 Book Entries",
                      "Track 14 Black Bunny notes and three paintings in Drunken Goddess Reflux. Find missing entries, check the order and see why some lists count 19.",
                      "/notes/", "dgr-theme dgr-guide", "database", main, extra_head=style, extra_script=script)




def build_platforms_page() -> str:
    mac_advice = ("Steam lists native macOS support. Check the Mac requirements before buying." if MAC else
                  f"Steam lists {OS_LIST}{'' if LINUX else ' only'}. Installing the Mac Steam client alone won’t run this build.")
    linux_note = ("Steam lists a native Linux build." if LINUX else
                  'Steam lists no native Linux build. <a href="#launch">Check Proton reports</a> before buying.')
    lang_info = ("15 languages, including English, Spanish (Spain and Latin America), French, German, Korean and both Simplified and Traditional Chinese"
                 if LANGUAGE_COUNT == 15 else f"{LANGUAGE_COUNT} languages including " + ", ".join(map(e, STEAM["languages"])))
    main = f"""<article class="prose wide">
<header class="article-head">
<h1>Drunken Goddess Reflux Platforms: Steam Deck, Mac, Mobile &amp; Demo</h1>
<p class="meta-line"><span>Drunken Goddess Reflux Guide · Updated 2026-12-28 · Ver. 1.0.2</span><span class="badge b-green">$4.99 on Steam</span></p>
<div class="answer-box"><p><strong>Play on Windows PC through Steam or on a Steam Deck with its built-in controls.</strong> The Steam release launched at $4.99 on December 8, 2026. There is no official browser version, {"native Mac app, " if not MAC else ""}mobile port, PS5 release or GeForce NOW cloud stream listed.</p>
<p><a href="#browser">Browser &amp; Mac</a> · <a href="#freeze">First drink freeze</a> · <a href="#steam-features">Steam features &amp; GeForce NOW</a> · <a href="#dlc">DLC prices</a> · <a href="#content-rating">NSFW &amp; content rating</a></p></div>
</header>
<h2 style="margin-top:.3em">Platform availability</h2>
<div class="scroll"><table>
<thead><tr><th>Platform</th><th>Available?</th><th>Price / Notes</th></tr></thead>
<tbody>
<tr><td><strong>Windows PC (Steam)</strong></td><td><span class="badge b-green">Available</span></td><td>$4.99 — official launch platform (WHO YOU / Alliance Arts, Ver. 1.0.2).</td></tr>
<tr><td><strong>Steam Deck</strong></td><td><span class="badge b-happy">{DECK_RATING}</span></td><td>Use the built-in controls. Valve flags external controllers as unsupported for the primary player on Deck. If the first drink freezes, check the <a href="#freeze">1.0.1 fix</a>.</td></tr>
<tr><td><strong>Linux desktop</strong></td><td>{"Native" if LINUX else "Windows build"}</td><td>{linux_note}</td></tr>
<tr><td><strong>Mac (macOS)</strong></td><td><span class="badge {"b-green" if MAC else "b-bad"}">{"Native" if MAC else "Not native"}</span></td><td>{"Native macOS build listed on Steam." if MAC else "No native macOS build listed on Steam."}</td></tr>
<tr><td><strong>GeForce NOW / Cloud Gaming</strong></td><td><span class="badge b-bad">Not listed</span></td><td>Not listed in NVIDIA's official GeForce NOW catalog (1,550 supported titles as of Dec 17, 2026); Steam Cloud syncs saves only.</td></tr>
<tr><td><strong>Mobile (iOS / Android)</strong></td><td><span class="badge b-bad">No</span></td><td>No official mobile port announced.</td></tr>
<tr><td><strong>PS5 / Nintendo Switch / Xbox</strong></td><td><span class="badge b-bad">No</span></td><td>PC-only release; no console dates announced.</td></tr>
<tr><td><strong>Public Steam Demo</strong></td><td><span class="badge b-bad">Canceled</span></td><td>Canceled in October 2026 ahead of Steam Next Fest; full version is out now.</td></tr>
</tbody>
</table></div>
<h2 id="browser">Can I play in a browser or on Mac?</h2>
<p>The Steam page opens in a browser, but the game requires installation. Check for App 4150720, published by Alliance Arts. A page offering an instant web port or an APK is outside that release.</p>
<p>On a Mac, check the operating system icons before buying. {mac_advice} On PS5, Xbox, Switch, iPhone and Android, there is no announced port date in the release information checked December 13.</p>
<h3>Steam Deck controls</h3>
<p>Valve rates the game {DECK_RATING} with the Deck’s own buttons. If you are docked and an external pad will not control the first player, try the built-in controls before changing Proton versions. A freeze during the toast needs a different check.</p>
<h2 id="freeze">Game freezes during the first drink?</h2>
<ol>
<li>Close the game and let Steam finish updating it to <strong>1.0.1 or later</strong>. The developer’s patch notes specifically cover a freeze during drinking scenes on some systems.</li>
<li>Check the version on the title screen, then retry the scene. The launch screenshot below shows 1.0.0, before the fix.</li>
<li>If the toast still locks up while streaming or recording, disable overlays and capture hooks (such as Discord Go Live, OBS game capture, or hardware acceleration), then verify game files in Steam under <strong>Properties → Installed Files</strong>.</li>
<li>If it still hangs, report the version, device and exact scene in the <a href="https://steamcommunity.com/app/4150720/discussions/0/564801369037612369/">developer’s bug thread</a>.</li>
</ol>
<h2 id="launch">Steam returns to Play before the title screen</h2>
<p><strong>Windows minimum:</strong> Windows 10 or 11 (64-bit), Core i5-9400, 8 GB RAM, GeForce GTX 1050 Ti with 4 GB VRAM and 2 GB free storage.</p>
<p>If you see <code>CreateProcess() returned 11c7</code> or Windows 11 <strong>Smart App Control</strong> blocks launch, update the game to <strong>Ver. 1.0.2 or later</strong> first—WHO YOU released Ver. 1.0.2 on December 17, 2026 specifically to fix the Smart App Control launch block on affected Windows 11 systems. Verify game files in Steam after updating. If it still fails, leave Windows protection enabled and report the exact error and game version in the bug thread.</p>
<p><strong>Linux and Steam Deck:</strong> A Deck rating does not guarantee the same result on desktop Linux. In Steam, open Properties → Compatibility and note your current selection. In Steam Discussions, Linux players report mixed results with Proton Hotfix and Experimental. If you test one, restore the previous selection if it fails.</p>
<h2 id="sound">The game opens but there’s no sound</h2>
<p>Play a scene with dialogue. If voices work, check Music and Sound Effects separately under Sound Settings. If everything is silent, check Master Volume, then leave the game running and open Windows Settings → System → Sound → Volume mixer. Check the game’s mute button and output device against the speakers or headset you’re using. Restart the game after switching outputs.</p>
<p>If the opening stays silent, include your audio device and which sounds are missing in the bug thread. These audio checks, also described by GamerBlurb, help narrow down the cause. Some players still report silence after switching devices.</p>
<h2 id="settings">Movement, controls and language</h2>
<p>Open <strong>Settings</strong> to change Exploration FOV or Movement Speed when walking around the bar. Use Special Effects ON/OFF to toggle visual effects. All three options arrived in 1.0.1.</p>
<p>The game is single-player, so there is no online co-op or crossplay option. Steam lists full controller support and Steam Input. Menus and subtitles support {lang_info}. The voice track is Japanese, so selecting English keeps the Japanese dialogue.</p>
<h2 id="mods">Where are the mods and Indonesian translation?</h2>
<p>Search Nexus Mods under <strong>Drunken Goddess Reflux</strong> for community projects such as “Indonesian Language Localization” (Indonesian is absent from Steam’s {LANGUAGE_COUNT} built-in languages), “RefluxLoader”, <strong>No Limit To Love</strong> (an unofficial custom-ending mod—the base Steam game has <a href="/endings/#secret-ending-check">11 official endings</a>), and <strong>PUKEY Online</strong> (a third-party 1v1 PvP multiplayer mod; official modes are strictly single-player). All Nexus Mods projects are unofficial and unsupported by Alliance Arts.</p>
<ol>
<li>Check the game version on the title screen against the mod or translation’s supported build. The loader has its own version number, so matching numbers alone do not establish compatibility.</li>
<li>Close the game and <a href="/beginner-guide/#save">back up your save files</a>. Read the mod’s Requirements and removal steps before changing any files. Use the loader only if the author calls for it.</li>
<li>Try one change at a time. If the title screen stops loading after a change, remove that mod using its author’s instructions and retry the base game before reporting a launch bug.</li>
</ol>
<h2 id="steam-features">Steam features, Points Shop, Trading Cards &amp; Roblox clones</h2>
<p>Verified against Steam App 4150720 (Ver. 1.0.2):</p>
<div class="scroll"><table>
<thead><tr><th>Feature</th><th>Status</th><th>Details</th></tr></thead>
<tbody>
<tr><td><strong>Single-Player Only (No Multiplayer)</strong></td><td><span class="badge b-green">Single-player</span></td><td>Strictly solo against Femme Soule; no online co-op, PvP, or crossplay mode.</td></tr>
<tr><td><strong>Steam Cloud &amp; Achievements</strong></td><td><span class="badge b-green">Supported</span></td><td>Cloud sync for <code>*.sav</code> files plus <a href="/achievements/">35 Steam achievements</a>.</td></tr>
<tr><td><strong>Controllers &amp; Family Sharing</strong></td><td><span class="badge b-green">Supported</span></td><td>Full controller support (DualShock, DualSense, Steam Input) and Steam Family Sharing.</td></tr>
<tr><td><strong>Steam Trading Cards &amp; Badges</strong></td><td><span class="badge b-bad">Not listed</span></td><td>No official Steam Trading Cards or profile badges are listed on the store page yet.</td></tr>
<tr><td><strong>Steam Points Shop Items</strong></td><td><span class="badge b-bad">Not listed</span></td><td>No official Points Shop avatars, animated stickers, or backgrounds are available yet.</td></tr>
<tr><td><strong>Steam Workshop</strong></td><td><span class="badge b-bad">Not listed</span></td><td>Community mods and translations are hosted externally (see <a href="#mods">Nexus Mods</a> above).</td></tr>
<tr><td><strong>Roblox Experiences</strong></td><td><span class="badge b-bad">Unofficial</span></td><td>Any "Drunken Goddess Reflux" or "Pukey Goddess" game on Roblox is an unofficial fan clone, not an Alliance Arts release.</td></tr>
</tbody></table></div>
<h2 id="dlc">Official DLC: Soundtrack, Digital Artworks &amp; Special Darling Edition</h2>
<p>Both optional Steam add-ons—and the official Special Darling Edition bundle—are collector extras and unlock zero extra endings, cards, drinks, or achievements:</p>
<div class="scroll"><table>
<thead><tr><th>Steam Add-On / Bundle (ID)</th><th>US Price</th><th>What Is Included</th></tr></thead>
<tbody>
<tr><td><strong>Drunken Goddess Reflux SOUNDTRACK</strong> (App 5614660)</td><td>$7.99</td><td>Official soundtrack featuring BGM and theme song <em>DEMON'S SHOT</em> (Aiobahn +81 / DEMONDICE).</td></tr>
<tr><td><strong>Drunken Goddess Reflux - DIGITAL ARTWORKS</strong> (App 5614680)</td><td>$7.99</td><td>66-page digital art book PDF plus select character illustrations and GIF animations.</td></tr>
<tr><td><strong>SPECIAL DARLING EDITION</strong> (Bundle 105995)</td><td>$16.77 (20% off $20.97)</td><td>Official Steam bundle combining the base game ($4.99), Soundtrack ($7.99), and Digital Artworks ($7.99).</td></tr>
</tbody></table></div>
<details class="note" style="margin:.9rem 0;padding:.75rem 1rem;border:1px solid #4c2640;border-radius:10px;background:#180c1c">
<summary style="cursor:pointer;font-weight:700;color:#f6ebf4">Official Steam Soundtrack track list (App 5614660 · Steam description notes 21 tracks, 22 titles listed)</summary>
<p style="margin:.6rem 0 0;font-size:.92rem">DEMON'S SHOT · PANDEMONIUM · WELCOME SHOT · VICE · BLACK MASS · DELIRIUM · BACCHANAL · VELVET WAKE · GRIM WAKE · MAD WAKE · LAST WAKE · LOUNGE · DAYDREAM · IDLE · GRACE · OMEN · CONFESSION · ABSOLUTION · RECKONING · REVELATION · BAD TRIP · DAMNATION</p>
</details>
<h2 id="content-rating">Content rating, nudity &amp; NSFW check</h2>
<p><strong>Does Drunken Goddess Reflux have nudity or explicit NSFW scenes? No.</strong> On Steam App 4150720, the only mature content descriptor is <strong>Content Descriptor ID 5</strong>: <em>"This game depicts characters drinking large amounts of alcohol from Hell, becoming heavily intoxicated, and vomiting."</em></p>
<ul>
<li><strong>No adult-only sexual content or nudity tag:</strong> Steam does not apply an age gate or nudity/sexual-content tag. Regional auto-ratings list <strong>DEJUS 12</strong> (Brazil: legal drugs, strong language, violence) and <strong>Steam Germany 16</strong> (violence, alcohol/tobacco, profanity).</li>
<li><strong>What to expect in-game:</strong> Suggestive teasing, dark comedy, and yandere dialogue during <a href="/characters/femme-soule/#room-scenes">Femme's room visits</a> and <a href="/endings/lussuria/">Lussuria</a>, but no explicit nudity in the base game.</li>
</ul>
<h2>Where to buy and play</h2>
<p>Download the full PC version directly from the <a href="{STEAM_URL}" rel="noopener noreferrer" target="_blank">official Steam store page (App 4150720)</a>. Select the base game in your Steam Library and choose Install. The Soundtrack and Digital Artworks are optional extras. Neither unlocks a story route.</p>
{fig_html("/assets/frames/title-menu-v100.webp", 959, 540, "In-game Ver. 1.0.0 PC title screen showing New Game, Continue, 99 Showdowns in Hell, Settings, and Delete Save Data", "Drunken Goddess Reflux Ver. 1.0.0 running on Windows PC (Steam).")}
<h2 id="streaming">Can I stream Drunken Goddess Reflux and monetize it?</h2>
<p>Yes. The <a href="https://alliance-arts.co.jp/en/news-detail/2794/">Alliance Arts streaming guidelines</a> allow individuals and companies to publish gameplay with platform revenue, subscriptions or tips. For a monetized stream or video, <strong>exclude the opening movie</strong>.</p>
<ol>
<li>Launch the game before going live. Start capture at the title menu shown above. Trim the startup movie from any monetized edit.</li>
<li>Label major story scenes and ending footage with a clear spoiler warning.</li>
<li>Keep your own gameplay or commentary in the upload. Standalone voice, music or sound-effect tracks and unedited reposts of official assets are prohibited.</li>
</ol>
<h2>Why was the Steam Demo canceled?</h2>
<p>In October 2026, WHO YOU and Alliance Arts canceled the planned Steam Next Fest public demo, citing concerns over AI-assisted copycat clones reproducing the game's presentation before launch and the difficulty of enforcing streaming restrictions on an open demo build. Closed playtests ran on Discord until the full Steam release in December 2026.</p>
<h2>Ready to start?</h2>
<p>If you just picked up the game on Steam, start with the <a href="/beginner-guide/">Beginner guide &amp; rules</a> for Candle unlocks, Overkill mechanics, and safe autosaving.</p>
</article>"""
    return page_shell(
        title="Drunken Goddess Reflux: Platforms, Deck & Freeze Fixes",
        desc="Where to play Drunken Goddess Reflux (Steam PC, Deck, Mac, Mobile), 15 languages, plus fixes for the first-drink freeze, 11c7 launch error and no sound.",
        rel_url="/platforms/",
        body_cls="dgr-theme dgr-guide",
        data_format="platform",
        main_html=main,
    )


def build_rules_page() -> str:
    rules = [
        ("Double", "match", "Match", "Levels 1–2", "Doubles coins earned/spent, drink ABV values, and progress toward Femme's next rule.", "100 coins"),
        ("Triple", "match", "Match", "Levels 3–5", "Triples coins earned/spent and drink ABV values, and triggers Femme's Deception again on the next turn.", "210 coins (paired)"),
        ("Water Chaser", "drink", "Drinks", "Levels 1–2", "Adds Water (−3 ABV) to the bottle pool for safe self-healing.", "50 coins"),
        ("Hellspirytus", "drink", "Drinks", "Level 1", "Adds Hellspirytus (9 ABV) to the bottle pool.", "100 coins"),
        ("Sudden Death", "drink", "Drinks", "Levels 2–5", "Restricts bottle options to drinks with 5 ABV or higher.", "100 coins"),
        ("Armageddon", "drink", "Drinks", "Levels 3–5", "Limits bottle options exclusively to Water (−3 ABV) and Hellspirytus (9 ABV).", "200 coins"),
        ("Astaquila", "drink", "Drinks", "Levels 3–5 (Goddess Fragment; ≥50% on Straight, Strong rate adjusted in Ver. 1.0.2)", "Halves Femme's current intoxication and bottles the removed half as Astaquila.", "200 coins"),
        ("Chaos Trick", "card", "Cards", "All Levels (≥2 House Specials)", "Transforms every Drunken Deception card in hand into a random card (excluding Demon's Liver and Bad Buzz).", "100 coins"),
        ("Brain Fog", "card", "Cards", "Levels 2–5", "Increases Required Intoxication on Drunken Deception cards by +20.", "200 coins"),
        ("Trick Tax", "card", "Cards", "Levels 2–5", "Requires coins each time you play a Drunken Deception card.", "200 coins"),
        ("Limit", "card", "Cards", "Levels 3–5", "Restricts you to playing only one random type of Drunken Deception card that turn.", "200 coins"),
        ("Hangover", "card", "Cards", "Levels 4–5", "Turns a random card in your hand into a Bad Buzz card (unlocks the Bad Buzz achievement).", "200 coins"),
        ("Demon's Decree", "match", "Match", "Levels 3–5", "Reverses alcohol on Femme: positive ABV lowers her meter while Water (−3 ABV) raises it.", "200 coins"),
        ("Last Call", "match", "Match", "Levels 3–5", "Femme can only be defeated by an Overkill (+10); non-Overkill wins reset her meter to Max −6.", "300 coins"),
        ("Femme's Blessing", "match", "Match", "Levels 4–5", "Unless you drink a glass stronger than Femme's, your own Max Intoxication drops by 10.", "300 coins"),
    ]
    badge_cls = {"drink": "b-green", "card": "b-happy", "match": "b-bad"}
    tr_html = "".join(
        f'<tr data-cat="{cat}"><td><strong>{e(name)}</strong></td>'
        f'<td><span class="badge {badge_cls[cat]}">{e(label)}</span></td>'
        f'<td>{e(lvls)}</td><td>{e(eff)}</td><td>{e(cost)}</td></tr>'
        for name, cat, label, lvls, eff, cost in rules
    )
    script = """<script>
(function(){
  var q = document.getElementById('rule-search');
  var btns = Array.prototype.slice.call(document.querySelectorAll('.filter-btn[data-filter]'));
  var rows = Array.prototype.slice.call(document.querySelectorAll('#rules-table tbody tr'));
  var count = document.getElementById('rule-count');
  var active = 'all';
  function apply(){
    var term = q ? q.value.trim().toLowerCase() : '';
    var shown = 0;
    rows.forEach(function(r){
      var ok = (active === 'all' || r.getAttribute('data-cat') === active) && (!term || r.textContent.toLowerCase().indexOf(term) !== -1);
      r.hidden = !ok;
      if(ok) shown++;
    });
    if(count) count.textContent = shown + ' / ' + rows.length + ' rules';
  }
  if(q) q.addEventListener('input', apply);
  btns.forEach(function(b){
    b.addEventListener('click', function(){
      active = b.getAttribute('data-filter');
      btns.forEach(function(x){ x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
      apply();
    });
  });
})();
</script>
"""
    main = f"""<article class="prose wide">
<header class="article-head">
<h1>All 15 Femme's Deception Rules in Drunken Goddess Reflux</h1>
<p class="meta-line"><span>Drunken Goddess Reflux Guide · Updated 2026-12-21 · Ver. 1.0.2</span><span class="badge b-bad">15 Rules</span></p>
<div class="answer-box"><p><strong>How Femme's Deception works:</strong> After every <strong>three glasses</strong> Femme drinks, she rolls a rule from the 15-rule pool below. Always click <strong>View Hand</strong> first, then pay 50–300 coins to reroll lethal modifiers like <strong>Last Call</strong>, <strong>Demon's Decree</strong>, or <strong>Femme's Blessing</strong>.</p><p><a href="#reroll">Which rules to reroll</a> · <a href="#pairings">Double rules &amp; counters</a></p></div>
</header>
<h2 style="margin-top:.3em">All 15 Femme's Deception rules</h2>
<div class="filter-bar" role="search">
<label for="rule-search" class="note" style="position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0)">Filter rules</label>
<input id="rule-search" class="filter-input" type="search" placeholder="Filter by rule name, level (e.g. Level 4) or effect..." autocomplete="off">
<div class="filter-pills" role="group" aria-label="Filter by rule category">
<button type="button" class="filter-btn" data-filter="all" aria-pressed="true">All (15)</button>
<button type="button" class="filter-btn" data-filter="drink" aria-pressed="false">Drinks (5)</button>
<button type="button" class="filter-btn" data-filter="card" aria-pressed="false">Cards (5)</button>
<button type="button" class="filter-btn" data-filter="match" aria-pressed="false">Match (5)</button>
</div>
<span id="rule-count" class="filter-count">15 / 15 rules</span>
</div>
<div class="scroll"><table id="rules-table">
<thead><tr><th>Rule</th><th>Category</th><th>Levels</th><th>Effect</th><th>Reroll Cost</th></tr></thead>
<tbody>{tr_html}</tbody>
</table></div>
<p class="note"><strong>Note on Prohibition:</strong> Some databases also list a 16th card rule named <strong>Prohibition</strong> (locking random cards in your hand for the turn). Because the official rule count is <strong>15</strong> and Prohibition currently lacks confirmed in-match level and reroll-cost data in Ver. 1.0.2, it is omitted from the 15-rule table above.</p>
{fig_html("/assets/frames/showdown-bottles.webp", 959, 540, "In-game showdown table showing three liquor bottles above the bar scoreboard before a rule roll", "Bottle rules such as Water Chaser, Armageddon, and Sudden Death replace the active drink pool.", eager=False)}
<h2 id="reroll">Which rules to reroll with coins</h2>
<p>Keep a buffer of <strong>200–350 coins</strong> entering Levels 3–5 so you are never forced into a run-ending modifier. Always press <strong>View Hand</strong> before paying to swap:</p>
<ul>
<li><strong>Reroll immediately (highest danger):</strong> <strong>Last Call</strong> (300 coins — resets Femme to Max −6 if you miss Overkill), <strong>Femme's Blessing</strong> (300 coins — cuts your max limit by 10 unless you out-drink her), and <strong>Demon's Decree</strong> (200 coins — positive ABV heals Femme instead of hurting her).</li>
<li><strong>Reroll if your hand depends on combos:</strong> <strong>Brain Fog</strong> (+20 required intoxication locks out upgraded cards), <strong>Trick Tax</strong> (charges coins per card), and <strong>Limit</strong> (one card type per turn).</li>
<li><strong>Usually keep:</strong> <strong>Water Chaser</strong> (cheap −3 ABV healing), <strong>Double</strong> (fast coins when you hold Check or Breakthrough), <strong>Astaquila</strong> (needed for the <a href="/achievements/">Astaquila achievement</a> if you can survive the ABV — see <a href="/drinks/#astaquila">Astaquila math</a>; Ver. 1.0.2 adjusted its appearance rate on Strong), and <strong>Hangover</strong> once if you still need the <strong>Bad Buzz</strong> achievement.</li>
</ul>
<h2 id="pairings">Double rules and late-game counters</h2>
<p>On Levels 2–5, Femme can roll <strong>two rules simultaneously</strong> (fixed or random pairs), pushing reroll costs to 210–350 coins to clear both. If you lack coins to swap out a lethal rule, use these counters:</p>
<ol>
<li><strong>Countering Demon's Decree:</strong> Use <a href="/cards/">Heaven or Hell</a> to turn a glass into <strong>Water (−3 ABV)</strong>; under Demon's Decree, forcing Femme to drink negative-ABV Water increases her intoxication instead of lowering it.</li>
<li><strong>Countering Last Call:</strong> Hold <a href="/cards/">Demon's Blessing</a> (×2 to ×5) plus <strong>Bell of Confusion</strong> to push Femme cleanly past +10 Overkill rather than chipping her down.</li>
<li><strong>Countering Armageddon:</strong> Never guess blind between Water (−3) and Hellspirytus (9). Lead with <strong>Check</strong> or skip your own shot with <strong>Breakthrough</strong> until you know where the 9 ABV bottle sits.</li>
</ol>
{fig_html("/assets/frames/overkill-bonus.webp", 959, 540, "In-game Overkill Bonus screen showing Femme Soule at 121/78 intoxication during a high-stakes showdown", "Under Last Call, clearing the +10 Overkill threshold is mandatory to close out the round.", eager=False)}
</article>"""
    return page_shell(
        title="Drunken Goddess Reflux Rules: All 15 Femme's Deceptions",
        desc="All 15 confirmed Femme's Deception rules in Drunken Goddess Reflux with level availability, coin reroll costs, card effects and which rules to skip.",
        rel_url="/rules/",
        body_cls="dgr-theme dgr-guide",
        data_format="database",
        main_html=main,
        extra_script=script,
    )


def build_strategy_page() -> str:
    # Single source of truth for Femme's round caps (Straight; Strong = 1.5x exact)
    round_caps = [
        ("L1R1", "Level 1 · Round 1", 1, 6),
        ("L1R2", "Level 1 · Round 2", 1, 12),
        ("L1R3", "Level 1 · Round 3 (Silver Key)", 1, 18),
        ("L2R1", "Level 2 · Round 1", 2, 36),
        ("L2R2", "Level 2 · Round 2", 2, 42),
        ("L2R3", "Level 2 · Round 3 (Golden Key)", 2, 48),
        ("L3R1", "Level 3 · Round 1 (Room Eligible)", 3, 66),
        ("L3R2", "Level 3 · Round 2 (Room Eligible)", 3, 72),
        ("L3R3", "Level 3 · Round 3 (Keys Return)", 3, 78),
        ("L4R1", "Level 4 · Round 1", 4, 108),
        ("L4R2", "Level 4 · Round 2", 4, 138),
        ("L4R3", "Level 4 · Round 3 (Final Glass)", 4, 168),
        ("L5R99", "Level 5 · Round 99 (A Toast to Hell)", 5, 258),
    ]
    cap_opts = "".join(
        f'<option value="{e(key)}"{" selected" if key == "L3R3" else ""}>{e(label)} (Straight {s} / Strong {round(s * 1.5)})</option>'
        for key, label, _lvl, s in round_caps
    )
    cap_rows = "".join(
        f'<tr><td><strong>{e(label)}</strong></td><td>{s}</td><td>{s + 10}</td><td>{round(s * 1.5)}</td><td>{round(s * 1.5) + 10}</td></tr>'
        for _key, label, _lvl, s in round_caps
    )
    caps_json = json.dumps(
        {key: {"label": label, "level": lvl, "straight": s, "strong": round(s * 1.5)} for key, label, lvl, s in round_caps},
        ensure_ascii=False,
    )
    style = """<style>
.calc-box{background:#1b0e1f;border:1px solid #6b3457;border-radius:12px;padding:1rem;margin:1rem 0}
.calc-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,180px),1fr));gap:.75rem}
.calc-field{display:flex;flex-direction:column;gap:.35rem;font-size:.9rem}
.calc-field label{color:#f3c8e0;font-weight:600}
.calc-field input,.calc-field select{width:100%;min-height:44px;color:#fff;background:#291329;border:1px solid #ab668d;border-radius:8px;padding:.55rem .7rem;font:inherit;box-sizing:border-box}
.calc-out{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,210px),1fr));gap:.75rem;margin-top:1rem}
.calc-card{background:#120815;border:1px solid #562947;border-radius:10px;padding:.85rem}
.calc-card small{display:block;color:#ff8fbc;font-weight:700;text-transform:uppercase;letter-spacing:.04em;font-size:.74rem}
.calc-val{display:block;font-size:1.35rem;font-weight:700;color:#69f3b1;margin:.2rem 0}
.calc-card p{margin:0;font-size:.86rem;color:#ead9e8}
.calc-card.warn .calc-val{color:#ff78a8}
</style>"""
    script = f"""<script>
(function(){{
  var CAPS = {caps_json};
  var elDiff = document.getElementById('calc-diff');
  var elRound = document.getElementById('calc-round');
  var elFcur = document.getElementById('calc-fcur');
  var elYcur = document.getElementById('calc-ycur');
  var elYmax = document.getElementById('calc-ymax');
  var elAbv = document.getElementById('calc-abv');
  var elMult = document.getElementById('calc-mult');
  var outWin = document.getElementById('out-win');
  var outWinNote = document.getElementById('out-win-note');
  var outOk = document.getElementById('out-ok');
  var outOkNote = document.getElementById('out-ok-note');
  var outGlass = document.getElementById('out-glass');
  var outGlassNote = document.getElementById('out-glass-note');
  var outAsta = document.getElementById('out-asta');
  var outAstaNote = document.getElementById('out-asta-note');
  var cardAsta = document.getElementById('card-asta');

  function num(el, fallback){{
    var v = parseInt(el.value, 10);
    return isNaN(v) ? fallback : Math.max(0, v);
  }}

  function recalc(){{
    var diff = elDiff.value === 'strong' ? 'strong' : 'straight';
    var info = CAPS[elRound.value] || CAPS.L3R3;
    var fMax = info[diff];
    var fCur = num(elFcur, 0);
    var yCur = num(elYcur, 0);
    var yMax = Math.max(1, num(elYmax, 24));
    var baseAbv = num(elAbv, 5);
    var mult = Math.max(1, parseInt(elMult.value, 10) || 1);

    var winNeed = Math.max(0, fMax - fCur);
    var okNeed = Math.max(0, (fMax + 10) - fCur);
    var boosted = Math.min(99, baseAbv * mult);

    outWin.textContent = winNeed + ' ABV';
    outWinNote.textContent = 'Femme cap ' + fMax + ' (exact hit wins). Current: ' + fCur + '/' + fMax + '.';

    outOk.textContent = okNeed + ' ABV';
    outOkNote.textContent = 'Overkill threshold ' + (fMax + 10) + ' (+10 over cap).' + (info.level >= 3 ? ' Opens Femme\\'s room.' : ' Bonus coins (room requires Level 3+).');

    outGlass.textContent = boosted + ' ABV';
    var gStatus = [];
    if(boosted >= 99) gStatus.push('Hits 99 ABV achievement cap');
    if(boosted >= okNeed && okNeed > 0) gStatus.push('Clears Overkill (+10)');
    else if(boosted >= winNeed && winNeed > 0) gStatus.push('Normal win (misses Overkill by ' + (okNeed - boosted) + ')');
    else if(winNeed > 0) gStatus.push('Short of normal win by ' + (winNeed - boosted));
    outGlassNote.textContent = gStatus.length ? gStatus.join(' · ') : 'Femme is already at or above cap.';

    var roomLeft = Math.max(0, yMax - yCur);
    var halfThresh = Math.ceil(fMax * 0.5);
    if(info.level < 3){{
      outAsta.textContent = 'Locked (Lv 1–2)';
      outAstaNote.textContent = 'Astaquila rule requires Level 3+ and the Goddess Fragment (Straight also needs Femme at 50%+ cap).';
      cardAsta.className = 'calc-card';
    }} else if(diff === 'straight' && fCur < halfThresh){{
      outAsta.textContent = 'Below 50% cap';
      outAstaNote.textContent = 'On Straight, needs Femme at ' + halfThresh + '+ (' + fCur + '/' + fMax + ' now) plus the Goddess Fragment.';
      cardAsta.className = 'calc-card';
    }} else if(fCur === 0){{
      outAsta.textContent = '0 ABV · Safe';
      outAstaNote.textContent = 'Femme is at 0/' + fMax + '. Ver. 1.0.2 adjusted Astaquila appearance rate on Strong.';
      cardAsta.className = 'calc-card';
    }} else {{
      var lo = Math.floor(fCur / 2);
      var hi = Math.ceil(fCur / 2);
      var abvTxt = lo === hi ? (lo + ' ABV') : (lo + '–' + hi + ' ABV');
      var safe = (yCur + hi) < yMax;
      var strongNote = diff === 'strong' ? ' Strong mode: Ver. 1.0.2 adjusted Astaquila rate.' : '';
      outAsta.textContent = abvTxt + (safe ? ' · Safe' : ' · Lethal');
      outAstaNote.textContent = 'YOU has ' + roomLeft + ' room (' + yCur + '/' + yMax + '). Exact cap hits lose, so glass must be strictly under ' + roomLeft + '.' + strongNote;
      cardAsta.className = safe ? 'calc-card' : 'calc-card warn';
    }}
  }}

  [elDiff, elRound, elFcur, elYcur, elYmax, elAbv, elMult].forEach(function(el){{
    if(el){{ el.addEventListener('input', recalc); el.addEventListener('change', recalc); }}
  }});
  recalc();
}})();
</script>
"""
    main = f"""<article class="prose wide">
<header class="article-head">
<h1>Drunken Goddess Reflux Strategy &amp; Overkill Calculator</h1>
<p class="meta-line"><span>Drunken Goddess Reflux Guide · Updated 2026-12-21 · Ver. 1.0.2</span><span class="badge b-true">Calculator &amp; Route</span></p>
<div class="answer-box"><p><strong>Fastest winning blueprint:</strong> Always use your free first bottle <strong>Change</strong> when dealt bad numbers, buy <strong>Greedy Soul I</strong> (Demon's Blessing) and <strong>Prideful Soul I</strong> (Heaven or Hell) early, keep a <strong>200–300 coin reserve</strong> from Level 3 onward to reroll lethal <a href="/rules/">Femme's Deception rules</a>, and check your exact Overkill or Astaquila numbers below before picking a glass.</p><p><a href="#calculator">Overkill &amp; Astaquila calculator</a> · <a href="#souls-order">Sin Soul buy order</a> · <a href="#round-targets">Level 1–5 targets</a> · <a href="#coin-budget">Coin budget</a></p></div>
</header>
<h2 id="calculator" style="margin-top:.3em">Overkill, Astaquila &amp; 99 ABV calculator</h2>
<p>Enter your current round and scoreboard values to check exact ABV needed for a normal win, a <strong>+10 Overkill</strong> win (required on Level 3+ for Femme's room), <strong>Demon's Blessing</strong> scaling, and whether you can survive an <strong>Astaquila</strong> shot.</p>
<div class="calc-box">
<div class="calc-grid">
<div class="calc-field"><label for="calc-diff">Difficulty</label><select id="calc-diff"><option value="straight" selected>Straight (Normal)</option><option value="strong">Strong (1.5× Cap)</option></select></div>
<div class="calc-field"><label for="calc-round">Level &amp; Round</label><select id="calc-round">{cap_opts}</select></div>
<div class="calc-field"><label for="calc-fcur">Femme Current Meter</label><input id="calc-fcur" type="number" min="0" max="500" value="60"></div>
<div class="calc-field"><label for="calc-ycur">YOU Current Meter</label><input id="calc-ycur" type="number" min="0" max="200" value="10"></div>
<div class="calc-field"><label for="calc-ymax">YOU Max Limit</label><input id="calc-ymax" type="number" min="1" max="200" value="24"></div>
<div class="calc-field"><label for="calc-abv">Glass Base ABV</label><input id="calc-abv" type="number" min="1" max="99" value="5"></div>
<div class="calc-field"><label for="calc-mult">Demon's Blessing Stack</label><select id="calc-mult"><option value="1">None (×1)</option><option value="2">Lv.1 (×2)</option><option value="3">Lv.2 (×3)</option><option value="4">Lv.3 (×4)</option><option value="5" selected>Max Lv.4 (×5)</option><option value="25">Two Max Cards (×25 → cap 99)</option></select></div>
</div>
<div class="calc-out" role="status" aria-live="polite">
<div class="calc-card"><small>Normal Win Needed</small><span id="out-win" class="calc-val">18 ABV</span><p id="out-win-note">Femme cap 78 (exact hit wins). Current: 60/78.</p></div>
<div class="calc-card"><small>Overkill (+10) Needed</small><span id="out-ok" class="calc-val">28 ABV</span><p id="out-ok-note">Overkill threshold 88 (+10 over cap). Opens Femme's room.</p></div>
<div class="calc-card"><small>Boosted Glass Output</small><span id="out-glass" class="calc-val">25 ABV</span><p id="out-glass-note">Normal win (misses Overkill by 3)</p></div>
<div id="card-asta" class="calc-card warn"><small>Astaquila Check</small><span id="out-asta" class="calc-val">30 ABV · Lethal</span><p id="out-asta-note">YOU has 14 room (10/24). Exact cap hits lose, so glass must be strictly under 14.</p></div>
</div>
</div>
{fig_html("/assets/frames/overkill-bonus.webp", 959, 540, "In-game Overkill Bonus screen with Femme at 121/78 intoxication and 687 coins on the bar scoreboard", "Hitting +10 or more over Femme's cap awards Overkill bonus coins and opens her private room from Level 3 onward.", eager=False)}
<h2 id="souls-order">Recommended Sin Soul buy order (50 coins each)</h2>
<p>Swallowing a <a href="/characters/sin-souls/">Sin Soul</a> during exploration permanently expands your specialty drink and card pool, and buying duplicates upgrades that card's higher tiers. Follow this buy order for clean story clears and achievement runs:</p>
<div class="scroll"><table>
<thead><tr><th>Priority</th><th>Sin Soul</th><th>Drink &amp; Card Unlocked</th><th>Why Buy Here</th></tr></thead>
<tbody>
<tr><td><strong>1st</strong></td><td><strong>Greedy Soul I–IV</strong></td><td>Mammotreau → <a href="/cards/">Demon's Blessing</a></td><td>Core burst engine (×2 to ×5). Enables clean Level 3 Overkills and the <a href="/achievements/">99 ABV achievement</a>.</td></tr>
<tr><td><strong>2nd</strong></td><td><strong>Prideful Soul I–IV</strong></td><td>Lucifabsinthe → <a href="/cards/">Heaven or Hell</a></td><td>Converts dangerous shots into Water (−3 ABV) for healing or 9 ABV Hellspirytus for finishers; essential in <a href="/endings/a-toast-to-hell/">99 Showdowns</a>.</td></tr>
<tr><td><strong>3rd</strong></td><td><strong>Slothful Soul I–IV</strong></td><td>Belphemead → <a href="/cards/">Bell of Confusion</a></td><td>Forces Femme to drink two glasses (up to 100% success at Max). Pairs with Check to close rounds safely.</td></tr>
<tr><td><strong>4th</strong></td><td><strong>Wrathful Soul I</strong></td><td>Satavodka → <a href="/cards/">Breakthrough</a></td><td>Breaks one glass and skips your own shot—your best emergency escape against high-ABV boards without burning Cool Off.</td></tr>
<tr><td><strong>Story Key</strong></td><td><strong>Lustful Soul I</strong></td><td><a href="/drinks/#asmoretto">Asmoretto</a> → <a href="/cards/">Pukey Kiss</a></td><td>Appears right after your first Level 3+ Overkill room visit. Buy immediately to unlock the <a href="/goddess-fragment-true-ending/">Goddess Fragment</a>.</td></tr>
<tr><td><strong>Late / Tank</strong></td><td><strong>Gluttonous &amp; Envious</strong></td><td>Beelzebourbon (Doping) &amp; Leviavit (Resetting Shot)</td><td>Strong sustain for Level 4–5 marathons; Envious requires unlocking 4 other House Specials first.</td></tr>
</tbody></table></div>
<h2 id="round-targets">All Level 1–5 Femme caps &amp; Overkill (+10) targets</h2>
<p>Every value below matches the calculator above. On Strong difficulty, Femme's intoxication limit scales by exactly <strong>1.5×</strong> (and no ending or achievement requires Strong):</p>
<div class="scroll"><table>
<thead><tr><th>Stage</th><th>Straight Cap</th><th>Straight Overkill (+10)</th><th>Strong Cap (1.5×)</th><th>Strong Overkill (+10)</th></tr></thead>
<tbody>{cap_rows}</tbody>
</table></div>
<h2 id="coin-budget">Turn-by-turn strategy &amp; coin budget by stage</h2>
<ol>
<li><strong>Levels 1–2 (build your deck):</strong> Spend 50 coins on Sin Souls before paying for extra drink rerolls. Use your <strong>free first Change</strong> every turn if all three bottles threaten your YOU limit, and always lead with <strong>Check</strong> before committing finishers.</li>
<li><strong>Level 3 (prepare for room visit + stool split):</strong> Hold <strong>200–300 coins</strong> to reroll lethal <a href="/rules/">Femme's Deception rules</a> (especially <strong>Last Call</strong> and <strong>Demon's Decree</strong>). Hit one Overkill (+10) win to unlock Lustful Soul I, stop visiting Femme's room after Visit 1 or 2 unless targeting <a href="/endings/lussuria/">Lussuria</a>, and verify your <a href="/how-to-use-keys/#stool-choices">Level 3 stool choice</a> after Round 3.</li>
<li><strong>Level 4 (108 / 138 / 168 on Straight):</strong> Always press <strong>View Hand</strong> before paying to swap rules. Save <strong>Cool Off</strong> strictly for emergencies (overusing it triggers <a href="/endings/self-pollution/">Self-Pollution</a>) and lean on <strong>Check + Demon's Blessing + Bell of Confusion</strong> to end rounds before Double/Triple rules snowball.</li>
<li><strong>Level 5 (99 Showdowns in Hell):</strong> Prioritize survival over fast kills—keep your own meter under 10 via <strong>Heaven or Hell → Water</strong>, keep a 300-coin rule-reroll buffer, and only spend <strong>400 coins (+5 rounds)</strong> or <strong>800 coins (+10 rounds)</strong> once your Player Level and core cards are upgraded.</li>
</ol>
{fig_html("/assets/frames/showdown-bottles.webp", 959, 540, "In-game showdown bottles labeled 5, 1, and 1 ABV above the Pandemonium bar mat", "Check the three dealt ABV values first and use your free Change before spending coins or cards.", eager=False)}
</article>"""
    return page_shell(
        title="Drunken Goddess Reflux Strategy & Overkill Calculator",
        desc="Interactive Overkill, Astaquila and 99 ABV calculator for Drunken Goddess Reflux, plus Sin Soul buy order, coin budget and Level 1–5 strategy.",
        rel_url="/strategy/",
        body_cls="dgr-theme dgr-guide",
        data_format="database",
        main_html=main,
        extra_head=style,
        extra_script=script,
    )


def main() -> None:
    m = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    write_page("index.html", build_homepage(m))
    write_page("how-to-use-keys/index.html", build_keys_page())
    write_page("goddess-fragment-true-ending/index.html", build_true_ending_page())
    write_page("cards/index.html", build_cards_page())
    write_page("drinks/index.html", build_drinks_page())
    write_page("rules/index.html", build_rules_page())
    write_page("strategy/index.html", build_strategy_page())
    write_page("beginner-guide/index.html", build_beginner_guide_page())
    write_page("achievements/index.html", build_achievements_page())
    write_page("notes/index.html", build_notes_page())
    write_page("platforms/index.html", build_platforms_page())
    write_page("endings/index.html", build_endings_hub())
    write_page("characters/index.html", build_characters_hub())
    write_page("characters/femme-soule/index.html", build_femme_page())
    write_page("characters/sin-souls/index.html", build_sin_souls_page())
    write_page("characters/cursed-souls/index.html", build_cursed_souls_page())
    build_ending_pages()
    build_trust_and_404()

    res = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "register_page.py"), str(ROOT), "drunken-goddess-reflux"],
        check=False,
    )
    if res.returncode != 0:
        sys.exit(res.returncode)
    sync_404_shell()
    print("Build complete.")


if __name__ == "__main__":
    main()
