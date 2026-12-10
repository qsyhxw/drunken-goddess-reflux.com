#!/usr/bin/env python3
"""Deterministic site builder for drunken-goddess-reflux.com (SOP v3.22–v3.28).

Builds the F9 homepage, all guide/database/ending/character pages, trust pages, and 404.html
from structured data + data/drunken-goddess-reflux-pages.json, then runs register_page.py
to sync navigation, breadcrumbs, related tasks, unified footer, and sitemap.
"""
import html
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = ROOT / "data" / "drunken-goddess-reflux-pages.json"
CSS_VER = "20261210"
SITE = "https://drunken-goddess-reflux.com"
UPDATED = "2026-12-10"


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
               extra_css=(), extra_head="", noindex=False, extra_script="") -> str:
    canonical = SITE + rel_url
    fmt_attr = f' data-format="{data_format}"' if data_format else ""
    return (
        head_html(title, desc, canonical, extra_css=extra_css, extra_head=extra_head, noindex=noindex)
        + f'\n<body class="{body_cls}"{fmt_attr}>\n'
        + header_html()
        + f"\n<main>\n{main_html}\n</main>\n"
        + '<footer class="site-footer"></footer>\n'
        + extra_script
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


def build_homepage(m: dict) -> str:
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
            f'<p>{e(f["a"])}</p>'
            f'<a class="dgr-faq-more" href="{e(f["href"])}">Read the full guide →</a></details>'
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
<li>Steam PC</li>
<li>$4.99</li>
<li>Released 2026-12-08</li>
<li>11 Endings · 12 Cards</li>
<li class="live">Updated {UPDATED}</li>
</ul>
<div class="dgr-actions">
<a class="btn" href="/how-to-use-keys/">How to use the keys</a>
<a class="btn btn-ghost" href="/endings/">All 11 endings</a>
</div>
</section>

<section id="guides">
<h2 class="dgr-sec">Pick a bar guide</h2>
<ul class="dgr-cards">{"".join(cards_li)}</ul>
</section>

<section id="endings-glance">
<h2 class="dgr-sec">11 endings at a glance</h2>
<div class="dgr-route-strip">
<strong>True End Path</strong>
<span>Silver &amp; Golden Keys → Buy <a href="/characters/sin-souls/">Lustful Soul I</a> (Asmoretto) → Win with <a href="/cards/">Pukey Kiss</a> → Clear Level 4 &amp; pick <em>Close Hell</em></span>
</div>
<div class="dgr-glance">
<div class="dgr-panel">
<div class="dgr-panel-head"><h3>True Endings</h3><span class="badge b-true">2 True</span></div>
<ul>
<li><a href="/endings/goddess-regained/">Goddess Regained</a> — Close Hell with Goddess Fragment</li>
<li><a href="/endings/riveder-le-stelle/">Riveder le Stelle</a> — Open door before 3 Cursed Souls</li>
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
<p><strong>Drunken Goddess Reflux</strong> (WHO YOU / Alliance Arts) is a shot-glass roulette and deception card game set inside Pandemonium, Hell's bar. Each showdown pits you against demon bartender <strong>Femme Soule</strong>: track alcohol proofs, play cards unlocked by Sin Souls, and push her past her intoxication limit before your own candles burn out.</p>
</div>
</section>

<section id="faq">
<h2 class="dgr-sec">Common questions</h2>
<div class="dgr-faq">{"".join(faq_html)}</div>
</section>
</div>"""

    return page_shell(
        title="Drunken Goddess Reflux Guide: Keys, Endings and Goddess Fragment",
        desc="Unofficial guide to Drunken Goddess Reflux: how to use the keys, all 11 endings, all 12 cards, Sin Souls and the Goddess Fragment true ending.",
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
<p class="meta-line"><span>Drunken Goddess Reflux Guide · Updated {UPDATED} · Steam PC</span><span class="badge b-green">Progression</span></p>
<div class="answer-box"><p><strong>Short answer:</strong> You do not click the keys in an inventory menu. Spend both keys through dialogue with Femme at her bar stool: once she returns them after Level 3, select <strong>"I want to open the door"</strong> to use the Silver and Golden keys.</p></div>
</header>
{fig_html("/assets/steam/trailer-3.jpg", 600, 338, "Femme Soule at the Pandemonium bar counter with three mystery shot glasses on the mat", "Femme handles key dialogue at her bar stool after Level 3.", eager=True)}
<h2>How to get the Silver and Golden keys</h2>
<ol>
<li><strong>Silver key:</strong> Win three rounds on Level 1 (if it does not enter your pocket automatically on your build, claim it from the wall mirror after the third win).</li>
<li><strong>Golden key:</strong> Win three rounds on Level 2 (again, check the wall mirror if it does not auto-collect).</li>
</ol>
<h2>Why the keys disappear in Level 3</h2>
<p>Femme swallows both keys when you enter Level 3. Keep playing through Level 3 showdowns — she returns the Silver and Golden keys after your third win in Level 3.</p>
<h2>Which door ending you get</h2>
<ul>
<li><strong>Riveder le Stelle (True End?):</strong> Open the door with both keys <em>before</em> collecting all three <a href="/characters/cursed-souls/">Cursed Souls</a> from the restroom mirror.</li>
<li><strong>Cocytus (Bad End):</strong> Open the door while holding both keys <em>and</em> all three Cursed Souls.</li>
</ul>
<h2>Next step: the Goddess Fragment</h2>
<p>After the keys, the real true ending requires the third key item, the Goddess Fragment. Follow the <a href="/goddess-fragment-true-ending/">Goddess Fragment and true ending route</a> to unlock <a href="/endings/goddess-regained/">Goddess Regained</a>.</p>
</article>"""
    return page_shell(
        title="How to Use the Keys in Drunken Goddess Reflux",
        desc="How to use the Silver and Golden keys in Drunken Goddess Reflux, and how Femme takes and returns them.",
        rel_url="/how-to-use-keys/",
        body_cls="dgr-theme dgr-guide",
        data_format="other",
        main_html=main,
    )


def build_true_ending_page() -> str:
    main = f"""<article class="prose">
<header class="article-head">
<h1>Goddess Fragment and the True Ending</h1>
<p class="meta-line"><span>Drunken Goddess Reflux Guide · Updated {UPDATED} · Steam PC</span><span class="badge b-true">True End Route</span></p>
<div class="answer-box"><p><strong>Short answer:</strong> Obtain the <strong>Goddess Fragment</strong> by winning a showdown after drinking <strong>Asmoretto</strong> and playing the <strong>Pukey Kiss</strong> card. Then win 3 rounds in Level 4 and choose <strong>"Close Hell"</strong> at the final glass to unlock <strong>Goddess Regained</strong>.</p></div>
</header>
{fig_html("/assets/steam/trailer-2.jpg", 600, 338, "Femme Soule drinking pink liquor across the counter with the FAM and YOU intoxication scoreboard", "Watch the intoxication scoreboard when timing Pukey Kiss to trigger an Overkill finish.", eager=True)}
<h2>Step 1: Unlock Asmoretto and Pukey Kiss</h2>
<ol>
<li>Buy <strong>Lustful Soul I</strong> for 50 coins during exploration (see the <a href="/characters/sin-souls/">Sin Souls &amp; drinks table</a>).</li>
<li>Unlocking Lustful Soul I adds <strong>Asmoretto</strong> to the drink pool.</li>
<li>Drink Asmoretto during a match to draw the <a href="/cards/">Pukey Kiss</a> card, which redirects that turn's incoming intoxication onto Femme.</li>
</ol>
<h2>Step 2: Trigger the Goddess Fragment</h2>
<p>Use <strong>Pukey Kiss</strong> at least once in a match where you drink Asmoretto and win that showdown. Aim for an Overkill victory at Story Level 3 or later if the fragment does not drop on an earlier standard win.</p>
<h2>Step 3: Reach Goddess Regained in Level 4</h2>
<ol>
<li>Carry the Goddess Fragment into Level 4 and win 3 rounds.</li>
<li>At the final glass, select <strong>"Close Hell"</strong> and confirm with <strong>"I'm sure"</strong> to unlock <a href="/endings/goddess-regained/">Goddess Regained</a>.</li>
</ol>
<h2>Alternate final choices</h2>
<ul>
<li>Picking <strong>"Keep Toasting"</strong> at the final glass unlocks the happy ending <a href="/endings/paradise-lost/">Paradise Lost</a>.</li>
<li>Choosing <strong>"Fear the pain of reality"</strong> or failing to close Hell leads to <a href="/endings/behold-hell-is-within-you/">Behold, Hell Is Within You</a>.</li>
</ul>
</article>"""
    return page_shell(
        title="Goddess Fragment and True Ending in Drunken Goddess Reflux",
        desc="How to get the Goddess Fragment with Pukey Kiss and reach the true ending, Goddess Regained, in Drunken Goddess Reflux.",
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
<p class="meta-line"><span>Drunken Goddess Reflux Guide · Updated {UPDATED} · Steam PC</span><span class="badge b-green">12 Cards</span></p>
<div class="answer-box"><p><strong>Database overview:</strong> All 10 drawable showdown cards plus 2 generated cards (Bad Buzz and Demon's Liver), with unlock drinks and Level 1 to Max scaling. Exact numbers follow the Steam launch build.</p></div>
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
{fig_html("/assets/steam/trailer-1.jpg", 600, 338, "Showdown table with five red-and-black deception cards held in front of Femme Soule", "Cards played during a showdown modify shot proofs, hand draws, or intoxication totals.")}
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
        desc="All cards in Drunken Goddess Reflux with effects, unlock conditions and level thresholds.",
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
        ("lussuria", "Lussuria", "bad", "Bad", "Visit Femme's room a third time after Overkill wins."),
        ("cocytus", "Cocytus", "bad", "Bad", "Open the door while holding all three Cursed Souls and both keys."),
        ("darling-died", "Darling Died", "bad", "Bad", "Suffer an Overkill loss, then fall down the restroom stairs."),
        ("self-pollution", "Self-Pollution", "bad", "Bad", "Use Cool Off repeatedly until max intoxication reaches 0 before glass selection."),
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
<p class="meta-line"><span>Drunken Goddess Reflux Guide · Updated {UPDATED} · Steam PC</span><span class="badge b-true">2 True</span><span class="badge b-happy">2 Happy</span><span class="badge b-bad">7 Bad</span></p>
<div class="answer-box"><p><strong>Complete ending list:</strong> Drunken Goddess Reflux features 11 endings — 1 real True ending (Goddess Regained), 1 door True? ending (Riveder le Stelle), 2 Happy endings, and 7 Bad endings. Select any ending below for step-by-step requirements.</p></div>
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
{fig_html("/assets/steam/trailer-5.jpg", 600, 338, "Femme Soule leaning forward across the dark bar counter with the intoxication meter at 25", "Final choices in Level 4 and door triggers determine which of the 11 endings plays.")}
<h2>Recommended route order</h2>
<ol>
<li>Clear Levels 1–3 and follow <a href="/how-to-use-keys/">How to use the keys</a> for <strong>Riveder le Stelle</strong> or <strong>Cocytus</strong>.</li>
<li>Unlock Asmoretto via <a href="/characters/sin-souls/">Lustful Soul I</a> and follow the <a href="/goddess-fragment-true-ending/">Goddess Fragment route</a> for <strong>Goddess Regained</strong> and <strong>Paradise Lost</strong>.</li>
<li>Clean up situational bad endings like <a href="/endings/self-pollution/">Self-Pollution</a> (using <a href="/cards/">Cool Off</a>) and <a href="/endings/pandoras-box/">Pandora's Box</a>.</li>
</ol>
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
<p class="meta-line"><span>Drunken Goddess Reflux Guide · Updated {UPDATED} · Steam PC</span><span class="badge b-green">Cast &amp; Souls</span></p>
<div class="answer-box"><p><strong>Cast overview:</strong> Pandemonium revolves around demon bartender <strong>Femme Soule</strong>, the seven <strong>Sin Souls</strong> that unlock drinks and cards, and the three <strong>Cursed Souls</strong> that decide the door ending.</p></div>
</header>
<h2 style="margin-top:.3em">Character roster</h2>
<div class="scroll"><table>
<thead><tr><th>Character</th><th>Role</th><th>Unlock or gameplay effect</th></tr></thead>
<tbody>
<tr><td><a href="/characters/femme-soule/"><strong>Femme Soule</strong></a></td><td>Demon of alcohol, hostess of Pandemonium</td><td>Main opponent. Pours shots, holds keys in Level 3, and unlocks Lussuria via room visits.</td></tr>
<tr><td><strong>Wandering soul (you)</strong></td><td>Unnamed player character who arrived in Hell</td><td>Playable protagonist throughout every showdown.</td></tr>
<tr><td><a href="/characters/sin-souls/"><strong>Sin Souls (7)</strong></a></td><td>Pride, Sloth, Lust, Wrath, Greed, Envy, Gluttony</td><td>Each Sin Soul unlocks one specialty drink and its tied showdown card.</td></tr>
<tr><td><a href="/characters/cursed-souls/"><strong>Cursed Souls (3)</strong></a></td><td>Souls found at the restroom mirror</td><td>Decide whether opening the door gives Cocytus or Riveder le Stelle.</td></tr>
<tr><td><strong>Black bunny</strong></td><td>Hidden collectible</td><td>Appears randomly (including in Femme's room); awards 50 coins and an achievement.</td></tr>
<tr><td><strong>Other patrons</strong></td><td>Unnamed background guests</td><td>Appear inside Pandemonium bar scenes.</td></tr>
</tbody>
</table></div>
{fig_html("/assets/steam/capsule-616x353.jpg", 616, 353, "Official key art of Femme Soule holding a pink bottle and shot glass inside Pandemonium", "Femme Soule hosts every showdown at the Pandemonium bar counter.")}
<h2>Key character guides</h2>
<ul>
<li><a href="/characters/femme-soule/">Femme Soule</a> — bar stool prompts, Pukey Kiss interaction, and Lussuria.</li>
<li><a href="/characters/sin-souls/">Sin Souls &amp; drinks</a> — full 7-soul table linking each drink to its card.</li>
<li><a href="/characters/cursed-souls/">Cursed Souls</a> — mirror spawn condition and door ending split.</li>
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
<p class="meta-line"><span>Drunken Goddess Reflux Guide · Updated {UPDATED} · Steam PC</span><span class="badge b-true">Main Antagonist</span></p>
<div class="answer-box"><p><strong>Femme Soule</strong> is the demon bartender of Pandemonium and your opponent in every showdown. She manages the bar stool key prompts, absorbs redirected intoxication from Pukey Kiss, and governs the Lussuria ending.</p></div>
</header>
{fig_html("/assets/steam/capsule-616x353.jpg", 616, 353, "Femme Soule smiling while holding a glowing pink liquor bottle and shot glass", "Femme Soule — hostess of Pandemonium.", eager=True)}
<h2>What matters for gameplay</h2>
<ul>
<li><strong>Keys in Level 3:</strong> She swallows the Silver and Golden keys entering Level 3 and returns them after your third Level 3 win. Spend them at her stool via the <a href="/how-to-use-keys/">keys guide</a>.</li>
<li><strong>Pukey Kiss &amp; Goddess Fragment:</strong> Redirecting intoxication onto her with <a href="/cards/">Pukey Kiss</a> and winning the match unlocks the <a href="/goddess-fragment-true-ending/">Goddess Fragment</a>.</li>
<li><strong>Lussuria ending:</strong> Beating her by Overkill and visiting her room three times triggers <a href="/endings/lussuria/">Lussuria</a>.</li>
</ul>
<h2>Voice &amp; design credits</h2>
<ul>
<li><strong>Japanese voice:</strong> Nanahira.</li>
<li><strong>Character design:</strong> odyk.</li>
</ul>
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
<tr><td><strong>Lustful Soul I</strong></td><td>Lust</td><td>Asmoretto</td><td><a href="/cards/">Pukey Kiss</a></td></tr>
<tr><td><strong>Wrathful Soul I</strong></td><td>Wrath</td><td>Satavodka</td><td><a href="/cards/">Breakthrough</a></td></tr>
<tr><td><strong>Greedy Soul I</strong></td><td>Greed</td><td>Mammotreau</td><td><a href="/cards/">Demon's Blessing</a></td></tr>
<tr><td><strong>Envious Soul I</strong></td><td>Envy</td><td>Leviavit</td><td><a href="/cards/">Resetting Shot</a></td></tr>
<tr><td><strong>Gluttonous Soul I</strong></td><td>Gluttony</td><td>Beelzebourbon</td><td><a href="/cards/">Doping</a></td></tr>
</tbody>
</table></div>
{fig_html("/assets/steam/bar-bg.jpg", 1438, 810, "Backlit purple bottle shelves inside Pandemonium bar where Sin Soul drinks are stored", "Unlocking Sin Souls expands the bar's specialty drinks and showdown card pool.")}
<h2>Priority unlock for the true ending</h2>
<p>Buy <strong>Lustful Soul I</strong> first (50 coins during exploration). It unlocks <strong>Asmoretto</strong>, which gives you <strong>Pukey Kiss</strong> — the card required for the <a href="/goddess-fragment-true-ending/">Goddess Fragment and true ending route</a>.</p>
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
{fig_html("/assets/steam/bar-bg.jpg", 1438, 810, "Dark purple interior of Pandemonium bar leading toward the back rooms and restroom mirror", "Check the restroom mirror after non-fatal losses to gather Cursed Souls.", eager=True)}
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
        desc="The three Cursed Souls of Drunken Goddess Reflux: where to find them and which endings they affect.",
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
            "desc": "How to get the Goddess Regained ending in Drunken Goddess Reflux: True end, unlock condition and steps.",
            "h1": "Goddess Regained",
            "badge": ("True End", "b-true"),
            "unlock": 'Complete Level 4 and choose "Close Hell" while holding the Goddess Fragment.',
            "steps": [
                "Unlock Asmoretto via Lustful Soul I, then win a showdown after drinking Asmoretto and using Pukey Kiss to obtain the Goddess Fragment.",
                "Win 3 rounds in Level 4.",
                'At the final glass, pick "Close Hell" and confirm with "I\'m sure".',
            ],
            "tips": [
                "If the fragment does not drop on a standard win, secure an Overkill victory at Story Level 3 or later while using Pukey Kiss.",
                'Sister ending: picking "Keep Toasting" on the exact same route unlocks <a href="/endings/paradise-lost/">Paradise Lost</a>.',
            ],
            "img": ("/assets/steam/trailer-2.jpg", 600, 338, "Femme Soule pouring pink liquor with the intoxication scoreboard displayed during the Goddess Regained route"),
        },
        {
            "slug": "riveder-le-stelle",
            "title": "Riveder le Stelle Ending in Drunken Goddess Reflux",
            "desc": "How to get the Riveder le Stelle ending in Drunken Goddess Reflux: True End? door unlock condition and steps.",
            "h1": "Riveder le Stelle",
            "badge": ('True? ("True End?")', "b-true"),
            "unlock": "Open the door with both the Silver and Golden keys before collecting all three Cursed Souls.",
            "steps": [
                "Collect the Silver and Golden keys and clear 3 wins in Level 3 so Femme returns them.",
                "Make sure you have fewer than three Cursed Souls from the restroom mirror.",
                'Speak with Femme at her stool and pick "I want to open the door".',
            ],
            "tips": [
                'The game labels this "True End?", but <a href="/endings/goddess-regained/">Goddess Regained</a> is the full Level 4 true ending.',
                'Opening the same door while holding all three <a href="/characters/cursed-souls/">Cursed Souls</a> triggers <a href="/endings/cocytus/">Cocytus</a> instead.',
            ],
            "img": ("/assets/steam/trailer-3.jpg", 600, 338, "Femme Soule across the counter with mystery glasses before the bar stool door prompt"),
        },
        {
            "slug": "paradise-lost",
            "title": "Paradise Lost Ending in Drunken Goddess Reflux",
            "desc": "How to get the Paradise Lost ending in Drunken Goddess Reflux: Happy end unlock condition and steps.",
            "h1": "Paradise Lost",
            "badge": ("Happy End", "b-happy"),
            "unlock": 'Complete Level 4 and choose "Keep Toasting" at the final glass.',
            "steps": [
                "Follow the Goddess Fragment setup with Asmoretto and Pukey Kiss.",
                "Win 3 rounds in Level 4.",
                'At the final glass, choose "Keep Toasting" instead of "Close Hell".',
            ],
            "tips": [
                'Only the final choice separates this happy ending from <a href="/endings/goddess-regained/">Goddess Regained</a>.',
            ],
            "img": ("/assets/steam/capsule-616x353.jpg", 616, 353, "Femme Soule raising a glass of pink liquor for the Keep Toasting happy ending"),
        },
        {
            "slug": "a-toast-to-hell",
            "title": "A Toast to Hell Ending in Drunken Goddess Reflux",
            "desc": "How to get the A Toast to Hell ending in Drunken Goddess Reflux: Happy end unlock condition and steps.",
            "h1": "A Toast to Hell",
            "badge": ("Happy End", "b-happy"),
            "unlock": "Clear 99 Showdowns in Hell.",
            "steps": [
                "Continue playing showdowns against Femme in Hell.",
                "Reach 99 cleared showdowns to unlock the ending.",
            ],
            "tips": [
                "This is a long endurance route — keep an eye on the in-game showdown counter and lean on defensive cards like <a href=\"/cards/\">Doping</a> and Check.",
            ],
            "img": ("/assets/steam/trailer-1.jpg", 600, 338, "Showdown hand of deception cards arranged on the bar mat during an extended Hell run"),
        },
        {
            "slug": "perdition",
            "title": "Perdition Ending in Drunken Goddess Reflux",
            "desc": "How to get the Perdition ending in Drunken Goddess Reflux: Bad end unlock condition and steps.",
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
            "img": ("/assets/steam/trailer-5.jpg", 600, 338, "Femme Soule leaning across the counter during a losing showdown with high intoxication"),
        },
        {
            "slug": "lussuria",
            "title": "Lussuria Ending in Drunken Goddess Reflux",
            "desc": "How to get the Lussuria ending in Drunken Goddess Reflux: Bad end unlock condition and steps.",
            "h1": "Lussuria",
            "badge": ("Bad End", "b-bad"),
            "unlock": "Visit Femme's room a third time.",
            "steps": [
                "Defeat Femme with an Overkill win to unlock room visits (focus on Levels 3–4 if earlier visits do not count).",
                "Visit Femme's room three times across the run to trigger Lussuria.",
            ],
            "tips": [
                "Check the room for the hidden Black bunny collectible (50 coins) while working toward the third visit.",
            ],
            "img": ("/assets/steam/capsule-616x353.jpg", 616, 353, "Portrait art of Femme Soule tied to the Lussuria room-visit bad ending"),
        },
        {
            "slug": "cocytus",
            "title": "Cocytus Ending in Drunken Goddess Reflux",
            "desc": "How to get the Cocytus ending in Drunken Goddess Reflux: Bad end unlock condition and steps.",
            "h1": "Cocytus",
            "badge": ("Bad End", "b-bad"),
            "unlock": "Open the door while holding all three Cursed Souls and both keys.",
            "steps": [
                "Collect all three Cursed Souls from the restroom mirror after non-fatal losses.",
                "Hold both the Silver and Golden keys after Level 3.",
                'Ask Femme at her bar stool to open the door.',
            ],
            "tips": [
                'If you want <a href="/endings/riveder-le-stelle/">Riveder le Stelle</a> instead, open the door <em>before</em> picking up the third <a href="/characters/cursed-souls/">Cursed Soul</a>.',
            ],
            "img": ("/assets/steam/bar-bg.jpg", 1438, 810, "Dim purple bar shelves inside Pandemonium before opening the Cocytus door"),
        },
        {
            "slug": "darling-died",
            "title": "Darling Died Ending in Drunken Goddess Reflux",
            "desc": "How to get the Darling Died ending in Drunken Goddess Reflux: Bad end unlock condition and steps.",
            "h1": "Darling Died",
            "badge": ("Bad End", "b-bad"),
            "unlock": "Suffer an Overkill loss, then go down the restroom stairs.",
            "steps": [
                "Lose a showdown by Overkill (pushing your intoxication at least 10 over your max limit).",
                "Head down the restroom stairs immediately afterward.",
            ],
            "tips": [
                "High-ABV cards like Demon's Blessing or Double-Fist make it easy to force an Overkill loss intentionally.",
            ],
            "img": ("/assets/steam/trailer-5.jpg", 600, 338, "High-intoxication showdown screen leading into the Darling Died Overkill loss"),
        },
        {
            "slug": "self-pollution",
            "title": "Self-Pollution Ending in Drunken Goddess Reflux",
            "desc": "How to get the Self-Pollution ending in Drunken Goddess Reflux: Secret bad end unlock condition and steps.",
            "h1": "Self-Pollution",
            "badge": ("Bad End · Secret", "b-bad"),
            "unlock": "Use Cool Off repeatedly until your maximum intoxication drops to 0 before glass selection.",
            "steps": [
                "Draw and play Cool Off (basic draw card).",
                "Keep playing Cool Off before selecting a glass until your max intoxication reaches 0.",
            ],
            "tips": [
                'Level 1 Cool Off reduces max intoxication by 3 per cast (higher levels reduce max by less), so lower-level Cool Off reaches 0 faster. See the <a href="/cards/">Cards table</a>.',
            ],
            "img": ("/assets/steam/trailer-1.jpg", 600, 338, "Showdown card hand showing intoxication-reducing deception cards for Self-Pollution"),
        },
        {
            "slug": "pandoras-box",
            "title": "Pandora's Box Ending in Drunken Goddess Reflux",
            "desc": "How to get the Pandora's Box ending in Drunken Goddess Reflux: Bad end unlock condition and steps.",
            "h1": "Pandora's Box",
            "badge": ("Bad End", "b-bad"),
            "unlock": "Examine the three paintings of the triptych in order.",
            "steps": [
                "Explore the bar rooms (including the restroom) to locate all three triptych paintings.",
                "Inspect the three paintings in their intended sequence to trigger Pandora's Box.",
            ],
            "tips": [
                "Look closely at the restroom wall for the second painting while exploring between showdowns.",
            ],
            "img": ("/assets/steam/bar-bg.jpg", 1438, 810, "Pandemonium bar interior where exploration reveals the triptych paintings for Pandora's Box"),
        },
        {
            "slug": "behold-hell-is-within-you",
            "title": "Behold, Hell Is Within You Ending in Drunken Goddess Reflux",
            "desc": "How to get the Behold, Hell Is Within You ending in Drunken Goddess Reflux: Bad end unlock condition and steps.",
            "h1": "Behold, Hell Is Within You",
            "badge": ("Bad End", "b-bad"),
            "unlock": 'Fail to close Hell in Level 4, or choose "Fear the pain of reality".',
            "steps": [
                "Reach the endgame with the Goddess Fragment so the final reality prompt appears.",
                'Select "Fear the pain of reality" (or fail the attempt to close Hell).',
            ],
            "tips": [
                'To get the true ending instead, follow <a href="/goddess-fragment-true-ending/">Goddess Fragment &amp; true ending</a> and pick "Close Hell" + "I\'m sure".',
            ],
            "img": ("/assets/steam/trailer-2.jpg", 600, 338, "Late-game bar showdown with Femme Soule leading to the final Hell decision"),
        },
    ]

    for s in specs:
        steps_li = "".join(f"<li>{x}</li>" for x in s["steps"])
        tips_li = "".join(f"<li>{x}</li>" for x in s["tips"])
        src, w, h, alt = s["img"]
        badge_label, badge_cls = s["badge"]
        main = f"""<article class="prose">
<header class="article-head">
<h1>{e(s["h1"])}</h1>
<p class="meta-line"><span>Drunken Goddess Reflux Guide · Updated {UPDATED} · Steam PC</span><span class="badge {badge_cls}">{e(badge_label)}</span></p>
<div class="answer-box"><p><strong>How to unlock:</strong> {e(s["unlock"])}</p></div>
</header>
{fig_html(src, w, h, alt, eager=True)}
<h2>Steps</h2>
<ol>{steps_li}</ol>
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
<li><a href="/cards/">All 12 cards</a> with drink unlocks and Level 1–Max scaling.</li>
<li><a href="/characters/">Characters</a>, <a href="/characters/sin-souls/">Sin Souls</a>, and <a href="/characters/cursed-souls/">Cursed Souls</a>.</li>
</ul>
<h2>Corrections and patch updates</h2>
<p>If a patch changes a card threshold, ending trigger, or item requirement, send the page URL and the updated in-game wording through the <a href="/contact/">Contact page</a>.</p>
</article>"""
    write_page(
        "about/index.html",
        page_shell("About | Drunken Goddess Reflux Guide", "About this unofficial Drunken Goddess Reflux guide.", "/about/", "dgr-theme dgr-guide", "", about_main),
    )

    contact_main = f"""<article class="prose">
<header class="article-head">
<h1>Contact</h1>
<p class="meta-line"><span>Updated {UPDATED}</span></p>
</header>
<p>Email: <a href="mailto:contact@megabonk.org">contact@megabonk.org</a></p>
<h2>What to include in a correction</h2>
<ul>
<li>The exact page URL on drunken-goddess-reflux.com.</li>
<li>Which card value, ending trigger, or key step changed in your game build.</li>
<li>Your game version or patch date if shown on the title screen.</li>
</ul>
</article>"""
    write_page(
        "contact/index.html",
        page_shell("Contact | Drunken Goddess Reflux Guide", "How to contact the Drunken Goddess Reflux guide.", "/contact/", "dgr-theme dgr-guide", "", contact_main),
    )

    privacy_main = f"""<article class="prose">
<header class="article-head">
<h1>Privacy Policy</h1>
<p class="meta-line"><span>Updated {UPDATED}</span></p>
</header>
<p>This site is a static HTML handbook hosted via Cloudflare Pages. Cloudflare may process standard server request logs and may inject Cloudflare Web Analytics (RUM) to measure page performance.</p>
<h2>Advertising and cookies</h2>
<p>We do not run third-party advertising networks or account logins on this site at the moment. If an advertising partner is added in the future, this policy will be updated before deployment.</p>
<h2>Email inquiries</h2>
<p>If you email <a href="mailto:contact@megabonk.org">contact@megabonk.org</a>, your message is handled through Gmail solely to reply to your inquiry or apply a guide correction.</p>
</article>"""
    write_page(
        "privacy/index.html",
        page_shell("Privacy Policy | Drunken Goddess Reflux Guide", "How drunken-goddess-reflux.com handles hosting logs, analytics and contact emails.", "/privacy/", "dgr-theme dgr-guide", "", privacy_main),
    )

    notfound_main = """<article class="prose">
<header class="article-head">
<h1>Page not found</h1>
<p class="meta-line"><span>Error 404</span></p>
</header>
<p>That bar route does not exist or has moved. Start from one of the main guides below:</p>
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
        page_shell("Page not found | Drunken Goddess Reflux Guide", "This page does not exist.", "/404.html", "dgr-theme dgr-guide", "", notfound_main, noindex=True),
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


def main() -> None:
    m = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    write_page("index.html", build_homepage(m))
    write_page("how-to-use-keys/index.html", build_keys_page())
    write_page("goddess-fragment-true-ending/index.html", build_true_ending_page())
    write_page("cards/index.html", build_cards_page())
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
