"""Steam and sitemap alerts. State is stored in bot-authored Issues."""
from pathlib import Path
import argparse, base64, gzip, hashlib, html, json, os, re, sys, time
import urllib.error, urllib.parse, urllib.request, urllib.robotparser
import xml.etree.ElementTree as ET

UA = "site-watch/1.0 (+notify-only; fan site content freshness)"
API = "https://api.github.com"
BODY_LIMIT = 60000
STATE_RE = re.compile(r"<!-- site-watch-state (\S+) -->")


class WatchError(Exception):
    pass


def http_get(url, headers=None, tries=3):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
            with urllib.request.urlopen(req, timeout=40) as r:
                data = r.read(4000001)
                if len(data) > 4000000 or urllib.parse.urlsplit(r.url).hostname != urllib.parse.urlsplit(url).hostname:
                    raise WatchError("Unexpected source size or redirect")
            if data[:2] == b"\x1f\x8b":
                data = gzip.decompress(data)
            if not data.strip():
                raise WatchError("empty response " + url)
            return data
        except (urllib.error.URLError, TimeoutError, WatchError) as e:
            last = e
            if isinstance(e, urllib.error.HTTPError) and e.code in (401, 403, 404):
                break
            time.sleep(5 * (i + 1))
    raise WatchError(f"fetch failed {url}: {last}")


# ---------- GitHub Issues as state + notification ----------

class Issues:
    def __init__(self, dry_run):
        self.repo = os.environ.get("GITHUB_REPOSITORY", "")
        self.token = os.environ.get("GITHUB_TOKEN", "")
        self.dry = dry_run or not (self.repo and self.token)

    def _call(self, method, path, payload=None):
        req = urllib.request.Request(
            API + path, method=method,
            data=json.dumps(payload).encode() if payload is not None else None,
            headers={"Authorization": "Bearer " + self.token, "User-Agent": UA,
                     "Accept": "application/vnd.github+json",
                     "X-GitHub-Api-Version": "2022-11-28"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read() or b"null")

    def last_state(self, label, key):
        """Newest issue (open or closed) carrying this key's state block."""
        if not (self.repo and self.token):
            return None, None
        prefix = f"/repos/{self.repo}/issues?state=all&labels={label}&per_page=100&sort=created&direction=desc"
        for page in range(1, 101):
            rows = self._call("GET", prefix + f"&page={page}")
            for item in rows:
                body = item.get("body") or ""
                if item["user"]["login"] != "github-actions[bot]" or f"site-watch-key {key} " not in body:
                    continue
                block = STATE_RE.search(body)
                if not block:
                    raise WatchError("Invalid state marker")
                return json.loads(base64.b64decode(block[1])), item["html_url"]
            if len(rows) < 100:
                return None, None
        raise WatchError("State lookup limit exceeded")

    def ensure_label(self, label, color):
        if self.dry:
            return
        try:
            self._call("POST", f"/repos/{self.repo}/labels", {"name": label, "color": color})
        except urllib.error.HTTPError as e:
            if e.code != 422:  # 422 = already exists
                raise

    def create(self, title, body, label, key, state, close=False):
        blob = base64.b64encode(json.dumps(state, separators=(",", ":")).encode()).decode()
        tail = f"\n\n<!-- site-watch-key {key} -->\n<!-- site-watch-state {blob} -->\n"
        if len(body) + len(tail) > BODY_LIMIT:
            body = body[: BODY_LIMIT - len(tail) - 40] + "\n\n…（已截断）"
        body += tail
        if len(body) > 65000:
            raise WatchError(f"state for {key} too large for an issue body; narrow include/limit")
        if self.dry:
            print("DRY-RUN", title)
            return "(dry-run)"
        it = self._call("POST", f"/repos/{self.repo}/issues", {"title": title, "body": body, "labels": [label]})
        if close:
            self._call("PATCH", f"/repos/{self.repo}/issues/{it['number']}", {"state": "closed", "state_reason": "completed"})
        return it["html_url"]




SITE = "https://drunken-goddess-reflux.com/"
APP = 4150720


def record(issues, mode, state, summary, lines, command, previous):
    label = {"news": "auto-sentinel", "patch_events": "auto-sentinel", "peers": "competitor-watch", "review": "steam-review"}[mode]
    state["at"] = time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime())
    if not lines and previous:
        print(mode, "unchanged", state["at"])
        return
    baseline = not previous and mode != "review"
    title = ("[基线] " if baseline else "[待复核] ") + summary
    body = [f"检测 {state['at']} · 上次记录 {previous or '首次采样'}", *lines]
    if not baseline:
        body += ["", "请核对来源后选择：数值同步 / 机制与路线人工审核 / 新增选题评估 / 无需改动。",
                 "本通知未改动攻略。", f"处理命令：`/{command} drunken-goddess-reflux.com" +
                 (" 事件" if command == "weihu" else "") + " 材料:<本 Issue 链接>`"]
    issues.ensure_label(label, "5319e7" if mode == "peers" else "d93f0b")
    link = issues.create(title, "\n".join(body), label, mode, state, close=baseline)
    print(mode, link)
    if not baseline and not issues.dry:
        with open(os.environ["MAIL_FILE"], "a", encoding="utf8") as out:
            print(title, link, "\n".join(body[:18]), sep="\n", file=out)


def news(issues):
    cfg = json.loads(Path("config/sentinel.json").read_text(encoding="utf8"))
    if cfg["appid"] != APP or cfg["feed"] != "steam_community_announcements":
        raise WatchError("Wrong Steam app or feed")
    source = f"https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?appid={APP}&count=20&feeds={cfg['feed']}"
    data = json.loads(http_get(source))["appnews"]
    if data["appid"] != APP or not data["newsitems"]:
        raise WatchError("Steam app mismatch or empty news")
    before, url = issues.last_state("auto-sentinel", "news")
    old = (before or {}).get("items", {})
    current, changes, affected = {}, [], set()
    for item in data["newsitems"]:
        gid = str(item["gid"])
        if (item["appid"] != APP or item["feedname"] != cfg["feed"] or
                not gid.isdigit() or gid in current or not item["title"].strip() or
                not item["contents"].strip() or not isinstance(item["date"], int)):
            raise WatchError("Invalid announcement")
        text = item["title"] + "\n" + item["contents"]
        digest = hashlib.sha256(text.encode()).hexdigest()[:16]
        current[gid] = digest
        if before and old.get(gid) != digest:
            title = re.sub(r"[^\w .:!?-]", " ", item["title"])[:120]
            changes.append(f"- {title} · {old.get(gid, '新增')} → {digest} · https://store.steampowered.com/news/app/{APP}/view/{gid}")
            for pattern, pages in cfg["impact"].items():
                if re.search(pattern, text, re.I):
                    affected.update(pages)
    if before and (len(current) < len(old) or not set(current).intersection(old)):
        raise WatchError("Steam returned a shortened or discontinuous feed")
    lines = []
    if changes:
        lines = [source, *changes, "### 需复核的页面（按关键词匹配）",
                 *["- " + SITE + p for p in sorted(affected | {"#updates"})]]
    print("Steam", len(current), "announcements")
    record(issues, "news", {"items": current}, f"Steam 官方公告 · {len(changes)} 条变化", lines, "weihu", url)
    partner_events(issues, cfg)


def partner_events(issues, cfg):
    source = f"https://store.steampowered.com/events/ajaxgetpartnereventspageable/?clan_accountid=0&appid={APP}&offset=0&count=20&l=english"
    data = json.loads(http_get(source))
    events = data.get("events")
    if not isinstance(events, list) or not events:
        raise WatchError("Steam partner events missing or empty")
    before, url = issues.last_state("auto-sentinel", "patch_events")
    old = (before or {}).get("events", {})
    current, changes, affected = {}, [], set()
    for ev in events:
        if ev.get("event_type") not in (12, 13, 14):
            continue
        gid = str(ev.get("gid", ""))
        title_raw = (ev.get("event_name") or "").strip()
        body_raw = ((ev.get("announcement_body") or {}).get("body") or "").strip()
        if (ev.get("appid") != APP or not gid.isdigit() or gid in current or
                not title_raw or not body_raw or not isinstance(ev.get("rtime32_start_time"), int)):
            raise WatchError("Invalid partner patch event")
        text = title_raw + "\n" + body_raw
        digest = hashlib.sha256(text.encode()).hexdigest()[:16]
        current[gid] = digest
        if before and old.get(gid) != digest:
            title = re.sub(r"[^\w .:!?-]", " ", title_raw)[:120]
            changes.append(f"- {title} · {old.get(gid, '新增')} → {digest} · https://store.steampowered.com/news/app/{APP}/view/{gid}")
            for pattern, pages in cfg["impact"].items():
                if re.search(pattern, text, re.I):
                    affected.update(pages)
    if not current:
        raise WatchError("No Steam patch events returned")
    if before and (len(current) < len(old) or not set(current).intersection(old)):
        raise WatchError("Steam returned a shortened or discontinuous patch event feed")
    lines = []
    if changes:
        lines = [source, *changes, "### 需复核的页面（按关键词匹配）",
                 *["- " + SITE + p for p in sorted(affected | {"#updates"})]]
    print("Steam", len(current), "patch events")
    record(issues, "patch_events", {"events": current}, f"Steam 官方补丁日志 · {len(changes)} 条变化", lines, "weihu", url)


def sitemap(host, limit):
    root = "https://" + host
    robot = urllib.robotparser.RobotFileParser()
    robot.parse(http_get(root + "/robots.txt").decode().splitlines())
    source = root + "/sitemap.xml"
    if not robot.can_fetch(UA, source):
        raise WatchError("Sitemap disallowed: " + host)
    xml = ET.fromstring(http_get(source))
    if not xml.tag.endswith("urlset") or not 1 <= len(xml) <= limit:
        raise WatchError("Unexpected sitemap: " + host)
    result = {}
    for node in xml:
        loc = node.findtext("{*}loc", "").strip()
        date = node.findtext("{*}lastmod", "").strip()[:10]
        if not loc.startswith(root + "/") or loc in result or re.search(r"[\s<>@]", loc):
            raise WatchError("Bad sitemap URL: " + host)
        if date:
            time.strptime(date, "%Y-%m-%d")
        result[loc] = date
    return result


def peers(issues):
    cfg = json.loads(Path("config/competitor-watch.json").read_text())
    before, url = issues.last_state("competitor-watch", "peers")
    old = (before or {}).get("urls", {})
    own = [n.text for n in ET.parse("sitemap.xml").iterfind(".//{*}loc")]
    def words(u):
        return set(re.findall("[a-z]{3,}", urllib.parse.urlsplit(u).path))
    current, lines = {}, []
    for host in cfg["competitors"]:
        urls = sitemap(host, cfg["max_urls"])
        print(host, len(urls), "URLs")
        if len(urls) < sum(k.startswith("https://" + host + "/") for k in old) / 2:
            raise WatchError("Sitemap count dropped by more than half")
        current.update(urls)
        for u, date in urls.items():
            if before and (u not in old or old[u] != date):
                best = max(own, key=lambda k: len(words(k) & words(u)))
                target = best if words(best) & words(u) else "未找到相近页面"
                lines.append(f"- {u} · {old.get(u, '新增')} → {date or '无日期'} · {target}")
    count = len(lines)
    if lines:
        lines = ["仅作为选题线索，需核实实际需求和本站正文。", *lines]
    record(issues, "peers", {"urls": current}, f"同行站点地图 · {count} 条新增或日期变化", lines, "buquan", url)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["news", "peers"])
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    (news if args.mode == "news" else peers)(Issues(args.dry_run))
