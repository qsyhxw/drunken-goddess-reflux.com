"""Validate both Steam responses before staging any publication."""
import sys
import argparse
import json
import os
import re
import subprocess
import time
from pathlib import Path

from site_watch import APP, SITE, Issues, WatchError, http_get, record

STORE = f"https://store.steampowered.com/api/appdetails?appids={APP}&l=english&cc=us"
DECK = f"https://store.steampowered.com/saleaction/ajaxgetdeckappcompatibilityreport?nAppID={APP}"
FILE = Path("data/steam-platforms.json")
ALLOWED = {str(FILE), "index.html", "platforms/index.html", "sitemap.xml"}
LANGS = set(("English|Simplified Chinese|Japanese|French|Italian|German|Spanish - Spain|"
             "Spanish - Latin America|Thai|Turkish|Portuguese - Brazil|Polish|Russian|"
             "Traditional Chinese|Korean|Dutch|Ukrainian|Portuguese - Portugal|Bulgarian|"
             "Czech|Danish|Finnish|Greek|Hungarian|Norwegian|Romanian|Swedish|Vietnamese").split("|"))


def parse(store, deck):
    entry = store[str(APP)]
    game = entry["data"]
    d = deck["results"]
    if (entry["success"] is not True or game["steam_appid"] != APP or game["name"] != "Drunken Goddess Reflux"
            or game["type"] != "game" or deck["success"] != 1 or d["appid"] != APP):
        raise WatchError("Unexpected Steam identity or response")
    oses = game["platforms"]
    if set(oses) != {"windows", "mac", "linux"} or any(type(v) != bool for v in oses.values()):
        raise WatchError("Invalid platform flags")
    langs, marker, footer = game["supported_languages"].partition("<br>")
    if not marker or "full audio support" not in footer or "Japanese<strong>*</strong>" not in langs:
        raise WatchError("Unexpected language or voice fields")
    labels = [x.strip() for x in langs.replace("Japanese<strong>*</strong>", "Japanese").split(",")]
    if not all(labels) or len(set(labels)) != len(labels) or not 1 <= len(labels) <= 40:
        raise WatchError("Invalid language list")
    rating = d["resolved_category"]
    if type(rating) != int or rating not in range(4) or not d["resolved_items"]:
        raise WatchError("Invalid Deck report")
    features = sorted(x["loc_token"] for x in d["resolved_items"])
    if len(features) != len(set(features)) or any(not re.fullmatch(r"#SteamDeckVerified_TestResult_\w+", f) for f in features):
        raise WatchError("Unexpected Deck features")
    raw_cats = game.get("categories")
    if not isinstance(raw_cats, list) or not raw_cats:
        raise WatchError("Invalid Steam categories")
    categories, seen_ids = [], set()
    for item in raw_cats:
        if not isinstance(item, dict) or type(item.get("id")) is not int or item["id"] <= 0:
            raise WatchError("Invalid Steam category id")
        desc = item.get("description")
        if not isinstance(desc, str) or not desc.strip() or item["id"] in seen_ids:
            raise WatchError("Invalid or duplicate Steam category")
        seen_ids.add(item["id"])
        categories.append({"id": item["id"], "description": desc.strip()})
    categories.sort(key=lambda x: x["id"])
    ach = game.get("achievements")
    ach_total = ach.get("total") if isinstance(ach, dict) else None
    if type(ach_total) is not int or not 1 <= ach_total <= 500:
        raise WatchError("Invalid Steam achievements count")
    price = game.get("price_overview")
    initial_usd = price.get("initial") if isinstance(price, dict) else None
    if not isinstance(price, dict) or price.get("currency") != "USD" or type(initial_usd) is not int or not 99 <= initial_usd <= 10000:
        raise WatchError("Invalid Steam USD initial price")
    return dict(appid=APP, platforms=oses, languages=sorted(labels), deck=rating, features=features,
                categories=categories, achievements_total=ach_total, price_initial_usd=initial_usd)


def needs_review(old, new):
    added = set(new["languages"]) - set(old["languages"])
    return (not new["platforms"]["windows"] or not set(old["languages"]) <= set(new["languages"])
            or len(added) > 3 or not set(new["languages"]) <= LANGS
            or any(v and not new["platforms"][k] for k, v in old["platforms"].items())
            or new["deck"] != 3 or old["features"] != new["features"]
            or old.get("categories") != new["categories"]
            or old.get("achievements_total") != new["achievements_total"]
            or old.get("price_initial_usd") != new["price_initial_usd"])


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def update_dates():
    path = Path("sitemap.xml")
    sitemap = path.read_text(encoding="utf8")
    today = time.strftime("%Y-%m-%d", time.gmtime())
    for page in ("index.html", "platforms/index.html"):
        if page not in git("diff", "--name-only", "HEAD").splitlines():
            continue
        loc = SITE + page.removesuffix("index.html")
        sitemap, n = re.subn(r"(<loc>" + re.escape(loc) + r"</loc>)(?:\s*<lastmod>[^<]+</lastmod>)?",
                             lambda m: m[1] + f"<lastmod>{today}</lastmod>", sitemap)
        if n != 1:
            raise WatchError("Missing or duplicate sitemap record")
    path.write_text(sitemap, encoding="utf8")


def verify_deploy(sha):
    repo = os.environ["GITHUB_REPOSITORY"]
    for _ in range(24):
        checks = json.loads(http_get(f"https://api.github.com/repos/{repo}/commits/{sha}/check-runs",
                                    {"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"]}, tries=1))
        for check in checks["check_runs"]:
            if check["name"] == "Cloudflare Pages" and check["head_sha"] == sha:
                if check["conclusion"] == "success":
                    print("Cloudflare Pages passed for", sha)
                    return
                if check["status"] == "completed":
                    raise WatchError(f"Cloudflare deployment failed for {sha}")
        time.sleep(10)
    raise WatchError(f"Cloudflare deployment not confirmed for {sha}")


def publish():
    changed = set(git("diff", "--name-only", "HEAD").splitlines())
    if not {str(FILE), "platforms/index.html"} <= changed or not changed <= ALLOWED:
        raise WatchError(f"Unexpected generated paths {changed}")
    for path in changed & {"index.html", "platforms/index.html"}:
        old = git("show", "HEAD:" + path)
        new = Path(path).read_text(encoding="utf8")
        pattern = r'<(?:title|h1)>.*?</(?:title|h1)>|<(?:link|meta|script src)[^>]*>'
        if re.findall(pattern, old) != re.findall(pattern, new):
            raise WatchError("Protected metadata changed")
    if os.environ.get("GITHUB_REF") != "refs/heads/main" or git("ls-remote", "origin", "refs/heads/main").split()[0] != git("rev-parse","HEAD"):
        raise WatchError("Concurrent change or non-main ref")
    git("add", "--", *sorted(changed))
    git("-c", "user.name=github-actions[bot]", "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
        "commit", "-m", "Sync validated Steam platform facts")
    git("push", "origin", "HEAD:refs/heads/main")
    if git("ls-remote", "origin", "refs/heads/main").split()[0] != git("rev-parse", "HEAD"):
        raise WatchError("Remote HEAD moved after sync")


def main(dry):
    old = json.loads(FILE.read_text(encoding="utf8"))
    current = parse(json.loads(http_get(STORE)), json.loads(http_get(DECK)))
    print(time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime()), current)
    if old == current:
        print("Steam data unchanged")
        return
    changes = [f"- {key}: {old.get(key)} → {value}" for key, value in current.items() if value != old.get(key)]
    lines = [STORE, DECK, *changes, SITE+"platforms/#settings", SITE+"platforms/#steam-features",
             SITE+"platforms/#browser", SITE+"achievements/", SITE+"#faq"]
    if needs_review(old, current):
        issues = Issues(dry)
        prev, url = issues.last_state("steam-review", "review")
        if not prev or prev["candidate"] != current or prev["old"] != old:
            record(issues, "review", {"candidate": current, "old": old}, "Steam 兼容性、商店特性或语言变化", lines, "weihu", url)
        print("REVIEW_REQUIRED: publication withheld")
        return
    print(*changes, sep="\n")
    if dry:
        print("DRY RUN: no writes")
        return
    if git("status", "--porcelain", "--untracked-files=no"):
        raise WatchError("Tracked files already modified")
    FILE.write_text(json.dumps(current, indent=2, sort_keys=True)+"\n", encoding="utf8")
    subprocess.run([sys.executable, "scripts/build_site.py"], check=True)
    update_dates()
    subprocess.run([sys.executable, "scripts/validate_site.py", "--candidate"], check=True)
    publish()
    verify_deploy(git("rev-parse","HEAD"))
    with open(os.environ["MAIL_FILE"], "a", encoding="utf8") as out:
        print("Steam 同步完成", git("rev-parse","HEAD"), *lines, sep="\n", file=out)
        if len(old.get("languages", [])) != len(current["languages"]):
            print("提示：/platforms/ 的 meta description 受 TDK 保护未自动改写，如语种数已变请人工评估是否更新。", file=out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    main(parser.parse_args().dry_run)
