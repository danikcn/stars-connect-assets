"""Offline v1 policy tests. Run from the assets repo root."""
import unittest
from check_policy import validate, ZERO
from review_release import check_channel

URL = "https://danikcn.github.io/stars-connect-assets/downloads/Stars-Connect-Android.apk"


class Policy(unittest.TestCase):
    def test_icons(self):
        event={"id":"newyear2027","from":"2026-12-27","until":"2027-01-15"}
        validate({"icon":"default","iconEvents":[event]})
        for events in ([event,event],[dict(event,until="2026-12-26")],
                       [dict(event,id="unknown")],[dict(event,until="2027-02-29")],{}):
            with self.assertRaises(ValueError):
                validate({"iconEvents":events})

    def test_default(self):
        validate({})
        validate({"schemaVersion":1})
        with self.assertRaises(ValueError):
            validate({"schemaVersion":2})

    def test_silent(self):
        validate({"update":{"android":{"latest":"1.0.0","url":URL}}})

    def test_thresholds(self):
        for low, prompt in [(ZERO,"0.2.0"),("0.2.0","0.2.0"),("0.2.0","0.9.0")]:
            validate({"update":{"android":dict(minimum=low,recommended=prompt,latest="0.10.0",url=URL)}})

    def test_prompt(self):
        def check(prompt):
            validate({"update":{"android":{"prompt":prompt}}})
        check({})
        check({"style":"compact","repeat":"once","ja":{"title":"新しい星空"},"en":{"message":"Try it"}})
        check({"repeat":"daily","pt-BR":{"retry":"Tentar novamente"}})
        for p in [None,{"repeat":"never"},{"style":"full"},{"en":{"message":"X"*101}},
                  {"en":{"title":"<b>Title</b>"}},{"zh":{}},{"es":{"secondary":3}}]:
            with self.assertRaises(ValueError):
                check(p)

    def test_blank_text(self):
        for blank in [None,"","  ","\t\n","\u3000"]:
            prompt={"repeat":blank,"style":blank,"ja":{"title":"有効"},
                    "en":dict.fromkeys(["title","message","primary","secondary","retry"],blank)}
            rule=dict(minimum=blank,recommended=blank,latest=blank,url=blank,prompt=prompt)
            data={"background":blank,"icon":blank,"update":{"android":rule},"disabledLevels":[2],
                  "features":{"mapDownload":{"enabled":False,"minVersion":blank,"excludeVersions":[blank," 0.1.1 "]}}}
            self.assertEqual(validate(data),[])
            rule["minimum"]=" 0.2.0 "
            self.assertEqual(validate(data),["android"])
            rule["url"]=" "+URL+" "
            self.assertEqual(validate(data),[])
            rule["latest"]="0.1.0"
            with self.assertRaises(ValueError):
                validate(data)

    def test_wrong_type(self):
        for d in ({"background":False},{"icon":[]},{"update":{"android":{"latest":False}}},
                  {"update":{"android":{"url":42}}},{"features":{"mapDownload":{"enabled":None}}},
                  {"disabledLevels":""},{"update":{"android":{"prompt":{"en":{"primary":0}}}}}):
            with self.assertRaises(ValueError):
                validate(d)

    def test_invalid(self):
        for r in [dict(recommended="2.0.0",latest="1.0.0",url=URL),dict(latest="1.0.0",url="http://example.org")]:
            with self.assertRaises(ValueError):
                validate({"update":{"android":r}})

    def test_rules(self):
        validate({"features":{"mapDownload":dict(enabled=True,minVersion="0.1.1",excludeVersions=["0.1.2"])}})
        with self.assertRaises(ValueError):
            validate({"features":{"mapDownload":{"enabled":"false"}}})


class ReleaseReview(unittest.TestCase):
    def test_nested_policy_with_localized_prompt(self):
        release = dict(minimum=ZERO, recommended=ZERO, latest=ZERO, url="",
                       prompt={"repeat": "daily", "ja": {"title": "更新"}})
        config = {"schemaVersion": 1, "features": {"mapDownload": {"enabled": False}},
                  "disabledLevels": [4], "update": {"android": release}}
        check_channel(config, "develop")
        release["latest"] = "1.2.3"
        check_channel(config, "main")
        with self.assertRaisesRegex(ValueError, "develop for android"):
            check_channel(config, "develop")

    def test_optional_platforms_and_blanks(self):
        check_channel({"schemaVersion": 1}, "develop")
        check_channel({"schemaVersion": 1, "update": {"ios": {"recommended": None, "url": " ", "latest": ""}}}, "develop")

    def test_develop_rejects_live_thresholds_and_links(self):
        for key in ("minimum", "recommended", "latest", "url"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "develop for windows"):
                check_channel({"schemaVersion": 1, "update": {"windows": {key: URL if key == "url" else "1.0.0"}}}, "develop")

    def test_main_rejects_test_links(self):
        check_channel({"schemaVersion": 1, "update": {"android": {"url": URL}}}, "main")
        for suffix in ("develop/app.apk", "gstars.test.apk"):
            link = URL.rsplit("/", 1)[0] + "/" + suffix
            with self.subTest(url=link), self.assertRaisesRegex(ValueError, "Test URL on main"):
                check_channel({"schemaVersion": 1, "update": {"android": {"url": link}}}, "main")

    def test_review_rejects_malformed_or_legacy_policy(self):
        for config in ({"features": {"mapDownload": {"enabled": "false"}}},
                       {"disabledLevels": [0]}, {"disabledLevels": [True]},
                       {"mapDownloadsEnabled": False}, {"android": {"url": URL}},
                       {"update": {"ios": {"prompt": {"repeat": "never"}}}}):
            with self.subTest(config=config), self.assertRaises(ValueError):
                check_channel({"schemaVersion": 1, **config}, "main")

    def test_release_requires_schema_version(self):
        for config in ({}, {"schemaVersion": 2}, {"schemaVersion": True}):
            with self.subTest(config=config), self.assertRaises(ValueError):
                check_channel(config, "main")


if __name__=="__main__":
    unittest.main()
