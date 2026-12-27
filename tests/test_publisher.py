import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs

import requests

from publisher.api import Client, Stop, callback, credentials
from publisher.listings import create, preview, publish, review, questions


class ShopTest(unittest.TestCase):
    """Exercise actual request serialization against a fake Etsy server."""

    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.path = self.root / "plan.json"
        (self.root / "hero.jpg").write_bytes(b"demo-photo")
        (self.root / "product.pdf").write_bytes(b"demo-file")
        self.plan = dict(shop_id=12, currency="USD",
                         listing=dict(title="Weekly planner", description="One PDF", quantity=3,
                                      type="download", price="4.50", when_made="2020_2026",
                                      who_made="i_did", taxonomy_id=45, tags=["planner pdf", "weekly menu"],
                                      is_supply=False, should_auto_renew=False),
                         images=[dict(path="hero.jpg", alt_text="A weekly spread")], files=["product.pdf"])
        self.path.write_text(json.dumps(self.plan))
        self.row = dict(shop_id=12, listing_id=20, state="draft", title="Weekly planner",
                        description="One PDF", quantity=3, listing_type="download",
                        should_auto_renew=False, price=dict(amount=450, divisor=100, currency_code="USD"))
        self.photos = [dict(listing_image_id=75, rank=1)]
        self.files = [dict(listing_file_id=68, filename="product.pdf")]
        self.calls = []
        self.fail = ""
        self.status = 503
        self.apply_activation = True
        transport = patch("requests.Session.send", side_effect=self.send)
        transport.start()
        self.addCleanup(transport.stop)
        auth = patch("publisher.api.credentials", return_value=("key", "test-secret", "test-access"))
        auth.start()
        self.addCleanup(auth.stop)
        self.client = Client()

    def send(self, req, **kwargs):
        self.assertTrue(req.url.startswith("https://api.etsy.com/v3/application/"))
        self.assertFalse(kwargs["allow_redirects"])
        self.assertEqual(req.headers["x-api-key"], "key:test-secret")
        self.assertEqual(req.headers["Authorization"], "Bearer test-access")
        self.calls.append(req)
        path = req.path_url.partition("?")[0].split("/application/")[1]
        response = requests.Response()
        if self.fail == path:
            response.status_code = self.status
            response._content = b'{"error":"test-secret"}'
            return response
        if req.method == "PATCH":
            self.assertEqual(path, "shops/12/listings/20")
            self.assertEqual(req.body, "state=active")
            if self.apply_activation:
                self.row["state"] = "active"
        payloads = {"users/me": {"shop_id":12, "user_id":2},
                    "shops/12": dict(shop_id=12, user_id=2, shop_name="Demo", currency_code="USD", is_vacation=False),
                    "shops/12/listings": self.row,
                    "shops/12/listings/20/images": self.photos[0] if self.photos else {},
                    "shops/12/listings/20/files": self.files[0] if req.method=="POST" else {"results":self.files},
                    "shops/12/listings/20/personalization": {"personalization_questions":[{}]},
                    "listings/20": self.row, "listings/20/images":{"results":self.photos},
                    "shops/12/listings/20":self.row}
        response.status_code = 201 if req.method=="POST" else 200
        response._content = json.dumps(payloads[path]).encode()
        return response

    def writes(self):
        return [r for r in self.calls if r.method != "GET"]

    def draft(self):
        self.path.write_text(json.dumps(self.plan))
        return create(self.client, self.path, preview(self.path)["draft_token"])

    def test_create_only_digital(self):
        self.assertEqual(self.draft()["state"], "draft")
        draft, photo, buyer = self.writes()
        body = parse_qs(draft.body)
        self.assertNotIn("state", body)
        self.assertEqual(body["type"], ["download"])
        self.assertEqual(body["price"], ["4.50"])
        self.assertEqual(body["tags"], ["planner pdf,weekly menu"])
        self.assertEqual(body["should_auto_renew"], ["false"])
        self.assertIn(b'name="image"; filename="hero.jpg"', photo.body)
        self.assertIn(b"A weekly spread", photo.body)
        self.assertIn(b'name="file"; filename="product.pdf"', buyer.body)
        self.assertNotIn(b"demo-photo", buyer.body)
        self.assertEqual([r.method for r in self.writes()], ["POST"] * 3)

    def test_physical_with_personalization(self):
        self.plan.update(files=[], personalization=[dict(type="text", label="Name", limit=10, required=True)])
        self.plan["listing"].update(type="physical", readiness_state_id=7, shipping_profile_id=9)
        self.row["listing_type"] = "physical"
        self.draft()
        self.assertIn("shipping_profile_id=9", self.writes()[0].body)
        self.assertIn("supports_multiple_personalization_questions=true", self.writes()[-1].url)
        q = json.loads(self.writes()[-1].body)["personalization_questions"][0]
        self.assertEqual(q["max_allowed_characters"], 10)
        self.assertEqual(q["question_type"], "text_input")

    def test_personalization_questions(self):
        forms = [dict(type="list", label="Font", required=True, options=["Block","Script"]),
                 dict(type="upload", label="Photos", required=True, files=2, labels=["Front","Back"])]
        self.assertEqual([q["question_type"] for q in questions(forms)], ["dropdown", "labeled_upload"])
        with self.assertRaises(Stop):
            questions([dict(forms[0], instructions="Pick a font")])

    def test_no_duplicate_after_interrupted_upload(self):
        self.fail = "shops/12/listings/20/images"
        with self.assertRaises(Stop) as ctx:
            self.draft()
        self.assertNotIn("test-secret", str(ctx.exception))
        self.assertIn('"listing_id": 20', (self.root / "plan.json.receipt.jsonl").read_text())
        with self.assertRaisesRegex(Stop, "Receipt"):
            self.draft()
        self.assertEqual(len(self.writes()), 2)

    def test_wrong_shop_currency_or_changed_file(self):
        before = preview(self.path)
        (self.root / "hero.jpg").write_bytes(b"changed")
        with self.assertRaises(Stop):
            create(self.client, self.path, before["draft_token"])
        for shop, currency in [(12,"CAD"), (22,"USD")]:
            self.plan.update(shop_id=shop, currency=currency)
            with self.assertRaises(Stop):
                self.draft()
        self.assertFalse(self.writes())

    def test_invalid_fields_rejected_before_creation(self):
        for key, value in [("state","active"), ("quantity",0), ("type","physical"),
                           ("tags",["name!" ]), ("price","-10")]:
            old = self.plan["listing"].get(key)
            self.plan["listing"][key] = value
            with self.assertRaises(Stop):
                self.draft()
            del self.plan["listing"][key]
            if old is not None:
                self.plan["listing"][key] = old
        self.assertFalse(self.writes())

    def test_review_publish_and_verify(self):
        snapshot = review(self.client, 20)
        self.assertEqual(snapshot["display_price"], "4.5")
        self.assertFalse(self.writes())
        receipt = publish(self.client, 20, snapshot["publish_token"], True)
        self.assertEqual(receipt["state"], "active")
        self.assertEqual(self.calls[-1].method, "GET")
        with self.assertRaises(Stop):
            publish(self.client, 20, snapshot["publish_token"], True)
        self.assertEqual(len(self.writes()), 1)

    def test_changed_listing_or_fee_missing(self):
        token = review(self.client, 20)["publish_token"]
        with self.assertRaises(Stop):
            publish(self.client, 20, token, False)
        self.row["price"]["amount"] += 1
        with self.assertRaises(Stop):
            publish(self.client, 20, token, True)
        self.row["price"]["amount"] -= 1
        self.files[0]["filename"] = "other.pdf"
        with self.assertRaises(Stop):
            publish(self.client, 20, token, True)
        self.assertFalse(self.writes())

    def test_blocked_drafts(self):
        self.files = []
        self.assertIsNone(review(self.client,20)["publish_token"])
        self.row["listing_type"] = "physical"
        self.photos = []
        self.assertIsNone(review(self.client,20)["publish_token"])
        for state in ("active","expired","sold_out","inactive"):
            self.row["state"] = state
            with self.assertRaises(Stop):
                publish(self.client,20,"abc",True)
        self.assertFalse(self.writes())

    def test_unknown_activation(self):
        self.apply_activation = False
        with self.assertRaisesRegex(Stop, "not verified"):
            publish(self.client,20,review(self.client,20)["publish_token"],True)
        self.assertEqual(len(self.writes()), 1)

    def test_no_following_redirect(self):
        self.fail = "listings/20"
        self.status = 302
        with self.assertRaisesRegex(Stop,"302"):
            review(self.client,20)
        self.assertFalse(self.writes())

    def test_callback_and_refresh(self):
        url = "https://example.test/cb"
        self.assertEqual(callback(url+"?state=random&code=ok",url,"random"),"ok")
        for bad in ["https://different.test/cb?state=random&code=ok",url+"?state=wrong&code=ok"]:
            with self.assertRaises(Stop):
                callback(bad,url,"random")
        with patch.dict("os.environ",{},clear=True), patch("publisher.api.vault") as vault, \
             patch("publisher.api.exchange") as exchange:
            record = dict(key="key",secret="secret",refresh="refresh",expires=0)
            vault.return_value.get_password.return_value = json.dumps(record)
            exchange.return_value = dict(record,access="new")
            self.assertEqual(credentials(), ("key","secret","new"))
            vault.return_value.set_password.assert_called_once()

    def test_official_example_preview_offline(self):
        example = Path("references/publishing.md").read_text(encoding="utf8").split("```json")[1].split("```")[0]
        self.path.write_text(example)
        for file in ("Previews/Cover.jpg","Uploads/Planner.pdf"):
            path = self.root / file
            path.parent.mkdir()
            path.write_bytes(b"test bytes")
        result = preview(self.path)
        self.assertEqual(len(result["assets"]), 2)
        self.assertTrue(result["draft_token"])
        self.assertFalse(self.writes())

    def test_login_locally_without_storing_codes(self):
        from publisher.api import login
        with patch("publisher.api.vault") as vault, patch("publisher.api.sys.stdin.isatty",return_value=True), \
             patch("publisher.api.secrets.token_urlsafe",side_effect=["v"*48,"random"]), \
             patch("builtins.print") as output, patch("builtins.input",return_value="https://example.test/cb"), \
             patch("publisher.api.getpass.getpass",side_effect=["app","private-secret","https://example.test/cb?state=random&code=veryprivate"]), \
             patch("publisher.api.request",return_value=dict(access_token="access",refresh_token="refresh",expires_in=3600)) as send:
            self.assertTrue(login()["connected"])
            self.assertEqual(send.call_args.kwargs["data"]["code_verifier"],"v"*48)
            self.assertNotIn("veryprivate",str(vault.return_value.set_password.call_args))
            self.assertNotIn("private-secret",str(output.call_args_list))
            self.assertNotIn("veryprivate",str(output.call_args_list))

    def test_owner_mismatch(self):
        self.row["shop_id"]=98
        with self.assertRaisesRegex(Stop,"mismatch"):
            review(self.client,20)
        self.assertFalse(self.writes())
