"""Rebuild and check the exact working tree, including bot candidates."""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

from steam_sync import FILE, LANGS


def check(value, reason):
    if not value:
        raise ValueError(reason)


def snapshot():
    paths = subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0")
    return {f: Path(f).read_bytes().replace(b"\r\n", b"\n") for f in paths
            if f.endswith((".html", ".json", ".xml"))}


def validate(candidate=False):
    steam = json.loads(FILE.read_text(encoding="utf8"))
    check(steam["appid"] == 4150720 and steam["deck"] == 3 and steam["platforms"]["windows"], "Unexpected Steam identity")
    check(set(steam["languages"]) <= LANGS and len(set(steam["languages"])) == len(steam["languages"]) >= 15, "Language list")
    check(isinstance(steam.get("categories"), list) and len(steam["categories"]) >= 5, "Steam categories")
    check(type(steam.get("achievements_total")) is int and steam["achievements_total"] >= 35, "Steam achievements count")
    check(type(steam.get("price_initial_usd")) is int and 99 <= steam["price_initial_usd"] <= 10000, "Steam initial price")
    before = snapshot()
    for args in (["build_site.py"], ["register_page.py", ".", "drunken-goddess-reflux", "--check"], ["content_gate.py", "."]):
        subprocess.run([sys.executable, "-B", "scripts/" + args[0], *args[1:]], check=True)
    check(before == snapshot(), "Generated pages drifted. Rebuild and commit before publishing.")
    if not candidate:
        subprocess.run(["git", "diff", "--exit-code", "--stat", "HEAD"], check=True)
    manifest = json.loads(Path("data/drunken-goddess-reflux-pages.json").read_text(encoding="utf8"))
    pages = {manifest["site"] + "/" + (row["slug"] + "/" if row["slug"] else "") for row in manifest["pages"]}
    sitemap = [n.text for n in ElementTree.parse("sitemap.xml").iterfind(".//{*}loc")]
    check(set(sitemap) == pages and len(sitemap) == len(pages), "Sitemap and registry disagree")
    integrations = json.loads(Path("config/integrations.json").read_text())["integrations"]
    analytics = [i for i in integrations if i.get("type") == "analytics"]
    ads = [i for i in integrations if i.get("type") == "ad" and i.get("position") == "body_end"]
    check(len(analytics) == 1 and analytics[0]["website_id"] == "3aee5af9-550f-455b-a243-9a69765b480d"
          and analytics[0]["src"] == "https://stats.megabonk.org/script.js", "Analytics baseline changed")
    check(len(ads) == 1 and ads[0]["src"] == "https://bicea.org/14/b8940daf656b3f436e3418170619860f",
          "Ad integration baseline changed")
    tag = '<script defer src="{}" data-website-id="{}"></script>'.format(analytics[0]["src"], analytics[0]["website_id"])
    ad_tag = '<script data-cfasync="false" src="{}"></script>'.format(ads[0]["src"])
    ad_excluded = set(ads[0].get("exclude", []))
    for f, data in before.items():
        if not f.endswith(".html"):
            continue
        html = data.decode()
        check(html.count(tag) == html.count("data-website-id=") == 1, f + ": analytics")
        if f in ad_excluded:
            check(html.count(ad_tag) == 0, f + ": unexpected ad tag")
        else:
            check(html.count(ad_tag) == 1 and (ad_tag + "\n</body>") in html, f + ": ad tag")
        check(not re.search(r"\{(?:deck|native|LANGUAGE_COUNT|DECK_RATING)\}", html), f + ": placeholder")
        for path in re.findall(r'(?:src|href)="(/assets/[^"?#]+)', html):
            check(Path(path[1:]).is_file(), f + ": missing " + path)
    check(sum(p.endswith(".html") for p in before) == len(pages) + 1, "Unexpected HTML inventory")
    print("PASS: build, registry, content, sitemap, assets, analytics, ads", len(pages), "+ 404")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", action="store_true")
    validate(parser.parse_args().candidate)
