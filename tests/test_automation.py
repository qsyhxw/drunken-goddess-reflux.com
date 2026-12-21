import copy
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import site_watch as watch
import steam_sync as sync
import notify_email


class Automation(unittest.TestCase):
    def setUp(self):
        self.old = json.loads(sync.FILE.read_text())
        self.new = copy.deepcopy(self.old)
        self.issues = Mock(dry=True)
        self.issues.last_state.return_value = (None, None)

    def test_language_addition_and_unchanged(self):
        self.assertFalse(sync.needs_review(self.old, self.new))
        self.new["languages"].append("Dutch")
        self.assertFalse(sync.needs_review(self.old, self.new))
        self.new["platforms"]["mac"] = True
        self.assertFalse(sync.needs_review(self.old, self.new))

    def test_review_changes(self):
        for key, value in [("languages", []), ("deck", 2), ("features", []),
                           ("languages", self.old["languages"] + ["Unknown"]),
                           ("languages", self.old["languages"] + ["Czech","Dutch","Danish","Greek"]),
                           ("categories", self.old["categories"] + [{"id": 29, "description": "Steam Trading Cards"}]),
                           ("achievements_total", 36),
                           ("price_initial_usd", 599)]:
            self.assertTrue(sync.needs_review(self.old, dict(self.old, **{key: value})))

    def test_steam_schema(self):
        game = dict(name="Drunken Goddess Reflux", steam_appid=watch.APP, type="game",
                    platforms=self.old["platforms"], supported_languages=", ".join(self.old["languages"]).replace(
                        "Japanese", "Japanese<strong>*</strong>") + "<br><strong>*</strong>languages with full audio support",
                    categories=list(reversed(self.old["categories"])),
                    achievements=dict(total=self.old["achievements_total"]),
                    price_overview=dict(currency="USD", initial=self.old["price_initial_usd"], final=399, discount_percent=20))
        data = {str(watch.APP): dict(success=True, data=game)}
        deck = dict(success=1, results=dict(appid=watch.APP, resolved_category=3,
                    resolved_items=[dict(loc_token=f) for f in self.old["features"]]))
        self.assertEqual(sync.parse(data, deck), self.old)
        for key, value in [("steam_appid", 0), ("platforms", {}), ("supported_languages", ""),
                           ("categories", []), ("achievements", {"total": 0}),
                           ("price_overview", {"currency": "EUR", "initial": 499}),
                           ("price_overview", {"currency": "USD", "initial": 0})]:
            with patch.dict(game, {key: value}), self.assertRaises(watch.WatchError):
                sync.parse(data, deck)
        with self.assertRaises(KeyError):
            sync.parse({}, deck)

    @patch("site_watch.http_get")
    def test_baseline_repeat_edit(self, fetch):
        item = dict(appid=watch.APP, feedname="steam_community_announcements", title="Patch",
                    date=1, gid="10", contents="keys and ending")
        ev = dict(appid=watch.APP, gid="200", event_type=13, event_name="Patch Notes Ver.1.0.2",
                  rtime32_start_time=10, announcement_body=dict(body="minor fixes"))
        def response(url, *args):
            if "ajaxgetpartnereventspageable" in url:
                return json.dumps(dict(events=[ev]))
            return json.dumps(dict(appnews=dict(appid=watch.APP, newsitems=[item])))
        fetch.side_effect = response
        state_by_key = {}
        self.issues.last_state.side_effect = lambda label, key: state_by_key.get(key, (None, None))
        def capture(title, body, label, key, state, close=False):
            state_by_key[key] = (state, "prev-" + key)
            return "url-" + key
        self.issues.create.side_effect = capture
        watch.news(self.issues)
        self.assertEqual(self.issues.create.call_count, 2)
        self.assertTrue(all(c.kwargs["close"] for c in self.issues.create.call_args_list))
        watch.news(self.issues)
        self.assertEqual(self.issues.create.call_count, 2)
        item["contents"] = "new card"
        watch.news(self.issues)
        self.assertIn("/cards/#card-level", self.issues.create.call_args.args[1])
        self.assertFalse(self.issues.create.call_args.kwargs["close"])
        item["contents"] = "Adjusted Last Call reroll cost, Round 99 skip, and added Steam Trading Cards."
        watch.news(self.issues)
        body = self.issues.create.call_args.args[1]
        self.assertIn("/rules/", body)
        self.assertIn("/endings/a-toast-to-hell/#mechanics", body)
        self.assertIn("/platforms/#steam-features", body)

    @patch("site_watch.http_get")
    def test_partner_small_update_event(self, fetch):
        cfg = json.loads(Path("config/sentinel.json").read_text(encoding="utf8"))
        ev1 = dict(appid=watch.APP, gid="100", event_type=13, event_name="Patch Notes Ver.1.0.1",
                   rtime32_start_time=10, announcement_body=dict(body="Fixed freeze"))
        ev2 = dict(appid=watch.APP, gid="101", event_type=13, event_name="Patch Notes Ver.1.0.2",
                   rtime32_start_time=20,
                   announcement_body=dict(body="Fixed Smart App Control launch block and adjusted Astaquila under Strong."))
        events_list = [ev1]
        fetch.side_effect = lambda *args: json.dumps(dict(events=events_list))
        watch.partner_events(self.issues, cfg)
        self.assertTrue(self.issues.create.call_args.kwargs["close"])
        self.issues.last_state.return_value = (self.issues.create.call_args.args[4], "baseline")
        watch.partner_events(self.issues, cfg)
        self.assertEqual(self.issues.create.call_count, 1)
        events_list.append(ev2)
        watch.partner_events(self.issues, cfg)
        body = self.issues.create.call_args.args[1]
        self.assertFalse(self.issues.create.call_args.kwargs["close"])
        self.assertIn("Patch Notes Ver.1.0.2", body)
        self.assertIn("/platforms/#launch", body)
        self.assertIn("/drinks/#astaquila", body)
        self.assertIn("/rules/", body)
        self.assertIn("/strategy/#calculator", body)
        self.issues.last_state.return_value = (self.issues.create.call_args.args[4], "second")
        events_list[:] = [ev2]
        with self.assertRaises(watch.WatchError):
            watch.partner_events(self.issues, cfg)

    @patch("site_watch.sitemap")
    def test_sitemap_change_and_collapse(self, read):
        read.side_effect = lambda host, limit: {"https://"+host+"/cards": "2026-12-01"}
        watch.peers(self.issues)
        state = self.issues.create.call_args.args[4]
        self.issues.last_state.return_value = (state, "baseline")
        watch.peers(self.issues)
        self.assertEqual(self.issues.create.call_count, 1)
        read.side_effect = lambda host, limit: {"https://"+host+"/cards": "2026-12-02"}
        watch.peers(self.issues)
        self.assertEqual(self.issues.create.call_count, 2)
        read.side_effect = lambda host, limit: {}
        with self.assertRaises(watch.WatchError):
            watch.peers(self.issues)

    @patch.dict(os.environ, GITHUB_REF="refs/heads/main")
    @patch("steam_sync.git")
    def test_block_extra_files_and_concurrent_push(self, git):
        git.return_value = "scripts/build_site.py"
        with self.assertRaises(watch.WatchError):
            sync.publish()
        git.side_effect = ["data/steam-platforms.json\nplatforms/index.html",
                           Path("platforms/index.html").read_text(encoding="utf8"), "new refs/heads/main", "old"]
        with self.assertRaises(watch.WatchError):
            sync.publish()
        self.assertFalse(any(c.args[0] == "push" for c in git.call_args_list))

    @patch("steam_sync.publish")
    def test_failed_gate_never_publishes(self, publish):
        self.new["languages"].append("Dutch")
        with patch.object(sync,"http_get",return_value="{}"), patch.object(sync,"parse",return_value=self.new), \
             patch.object(sync,"git",return_value=""), patch.object(Path,"write_text"), patch.object(sync,"update_dates"), \
             patch.object(subprocess,"run",side_effect=[None,subprocess.CalledProcessError(1,"gate")]), \
             self.assertRaises(subprocess.CalledProcessError):
            sync.main(False)
        publish.assert_not_called()

    @patch.dict(os.environ, MOCK_MAIL="1", GMAIL_USERNAME="bot@example.invalid", GMAIL_APP_PASSWORD="mock", PATCH_ALERT_EMAIL="owner@example.invalid")
    @patch("smtplib.SMTP_SSL")
    @patch.object(sys,"argv",["notify_email.py","--subject","test","--body","check"])
    def test_mock_mail(self, smtp):
        notify_email.main()
        smtp.return_value.__enter__.return_value.send_message.assert_called_once()
