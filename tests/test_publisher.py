import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs

import requests

from publisher.api import Client, Stop, callback, credentials
from publisher.listings import create, preview, publish, review, questions, field_preview, add_fields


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
        self.fields = []
        self.drop_fee = False
        self.profile = dict(shop_id=12, readiness_state_id=7, readiness_state="made_to_order",
                            min_processing_days=3, max_processing_days=5)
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
        if path.endswith("/personalization") and req.method == "POST":
            self.fields = json.loads(req.body)["personalization_questions"]
            self.row["is_personalizable"] = True
            for i, item in enumerate(self.fields):
                item["question_id"] = i + 1
                for index, option in enumerate(item.get("options", []), 1):
                    option.setdefault("option_id", index)
                fee = item.pop("add_on_price", None)
                if fee and not self.drop_fee:
                    item["add_on_price"] = dict(amount=round(fee*100), divisor=100, currency_code="USD")
        payloads = {"users/me": {"shop_id":12, "user_id":2},
                    "shops/12": dict(shop_id=12, user_id=2, shop_name="Demo", currency_code="USD", is_vacation=False),
                    "shops/12/listings": self.row,
                    "shops/12/listings/20/images": self.photos[0] if self.photos else {},
                    "shops/12/listings/20/files": self.files[0] if req.method=="POST" and self.files else {"results":self.files},
                    "shops/12/listings/20/personalization": {"personalization_questions":self.fields},
                    "listings/20/personalization": {"personalization_questions":self.fields},
                    "shops/12/readiness-state-definitions/7": self.profile,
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
        self.assertNotIn("seo_review", result["plan"]["listing"])
        self.assertEqual(result["seo_review"]["slots"][0]["tag"], "weekly meal planner")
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

    def made_to_order(self):
        self.plan["listing"]["when_made"] = "made_to_order"
        self.row["when_made"] = "made_to_order"
        self.plan["files"] = []
        self.files = []
        self.plan["personalization"] = [
            dict(type="upload", label="Pet portrait photo", required=True, files=1),
            dict(type="text", label="Pet name", required=False, limit=16, instructions="Leave blank to omit the name.")]

    def test_made_to_order_no_instant_delivery(self):
        self.made_to_order()
        self.draft()
        self.assertFalse(any(req.path_url.endswith("/files") for req in self.writes()))
        status = review(self.client, 20)
        self.assertEqual(status["fulfillment"], "digital_made_to_order")
        self.assertFalse(status["blockers"])
        self.assertEqual(status["personalization"]["personalization_questions"][0]["question_type"], "unlabeled_upload")
        self.assertEqual(publish(self.client,20,status["publish_token"],True)["state"], "active")

    def test_made_to_order_wrong_file(self):
        self.made_to_order()
        self.plan["files"] = ["product.pdf"]
        with self.assertRaisesRegex(Stop,"after purchase"):
            self.draft()
        self.files = [dict(listing_file_id=68,filename="product.pdf")]
        self.assertIsNone(review(self.client,20)["publish_token"])
        self.assertFalse(self.writes())

    def test_no_instant_personalization(self):
        self.plan["personalization"] = [dict(type="text",label="Name",limit=20,required=True)]
        with self.assertRaisesRegex(Stop,"seller-personalized"):
            self.draft()
        self.assertFalse(self.writes())

    def test_paid_optional_text_and_change(self):
        self.made_to_order()
        self.plan["personalization"][1]["add_on_price"] = "4.25"
        self.draft()
        payload = json.loads(self.writes()[-1].body)
        self.assertEqual(payload["personalization_questions"][1]["add_on_price"],4.25)
        receipt = review(self.client,20)
        self.fields[1]["add_on_price"]["amount"] = 625
        with self.assertRaisesRegex(Stop,"changed"):
            publish(self.client,20,receipt["publish_token"],True)
        self.assertFalse(any(r.method == "PATCH" for r in self.calls))

    def test_missing_fee_on_readback(self):
        self.made_to_order()
        self.drop_fee = True
        self.plan["personalization"][1]["add_on_price"] = "3.00"
        with self.assertRaisesRegex(Stop,"fee not confirmed"):
            self.draft()

    def test_incompatible_profile(self):
        self.made_to_order()
        self.plan["listing"].update(type="physical",readiness_state_id=7,shipping_profile_id=9)
        self.row.update(listing_type="physical",readiness_state_id=7)
        self.profile["readiness_state"] = "ready_to_ship"
        with self.assertRaisesRegex(Stop,"processing profile"):
            self.draft()
        self.assertFalse(self.writes())
        self.assertIsNone(review(self.client,20)["publish_token"])
        self.profile["readiness_state"] = "made_to_order"
        self.draft()
        self.assertTrue(review(self.client,20)["publish_token"])

    def test_required_field_cannot_charge_extra(self):
        self.made_to_order()
        self.plan["personalization"][1].update(required=True,add_on_price="5.00")
        with self.assertRaisesRegex(Stop,"optional text"):
            self.draft()
        self.assertFalse(self.writes())

    def setup_fields(self):
        self.row.update(listing_type="physical",is_personalizable=False)
        self.path.write_text(json.dumps({"personalization":[
            {"type":"text","label":"Name on front","limit":12,"required":True},
            {"type":"list","label":"Lettering style","options":["Block","Script"],"required":True}]}))

    def test_buyer_controls_enable_without_activation(self):
        self.setup_fields()
        previewed = field_preview(self.client,20,self.path)
        self.assertFalse(self.writes())
        result = add_fields(self.client,20,self.path,previewed["fields_token"])
        self.assertTrue(result["personalization_enabled"])
        self.assertEqual(self.row["state"],"draft")
        self.assertEqual([f["question_type"] for f in self.fields],["text_input","dropdown"])
        self.assertEqual(len(self.writes()),1)
        self.assertIn("/personalization?",self.writes()[0].url)
        with self.assertRaisesRegex(Stop,"Duplicate"):
            field_preview(self.client,20,self.path)

    def test_active_guard_and_preservation(self):
        self.setup_fields()
        self.row.update(state="active",is_personalizable=True)
        self.fields=[dict(question_type="text_input",question_id=11,question_text="Note",required=False,
                          max_allowed_characters=15,add_on_price=dict(amount=250,divisor=100,currency_code="USD")),
                     dict(question_type="dropdown",question_id=12,question_text="Layout",required=True,
                          options=[dict(option_id=5,label="Top"),dict(option_id=6,label="Bottom")])]
        stamp=field_preview(self.client,20,self.path)["fields_token"]
        with self.assertRaisesRegex(Stop,"allow-active"):
            add_fields(self.client,20,self.path,stamp)
        self.assertFalse(self.writes())
        add_fields(self.client,20,self.path,stamp,True)
        sent=json.loads(self.writes()[0].body)["personalization_questions"]
        self.assertEqual(len(sent),4)
        self.assertEqual(sent[0]["add_on_price"],2.5)
        self.assertEqual(sent[0]["question_id"],11)
        self.assertEqual(sent[1]["options"][1]["option_id"],6)

    def test_stale_form_guard(self):
        self.setup_fields()
        stamp=field_preview(self.client,20,self.path)["fields_token"]
        self.row.update(is_personalizable=True)
        self.fields=[dict(question_type="text_input",question_id=3,question_text="Message",required=True,
                          max_allowed_characters=30)]
        with self.assertRaisesRegex(Stop,"changed"):
            add_fields(self.client,20,self.path,stamp)
        self.assertFalse(self.writes())

    def test_compare_personalization_to_original_plan(self):
        self.made_to_order()
        self.draft()
        self.assertTrue(review(self.client,20,self.path)["publish_token"])
        self.fields[0]["required"] = False
        with self.assertRaisesRegex(Stop,"different personalization"):
            review(self.client,20,self.path)
