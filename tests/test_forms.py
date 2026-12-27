import json
from pathlib import Path
import unittest

from scripts.check import check


def review(*fields, **settings):
    return check({"order_form": {"fields": list(fields), **settings}})


class FormReview(unittest.TestCase):
    def setUp(self):
        self.text = dict(type="text", label="Name", required=True, limit=8, example="Mia Rose")
        self.upload = dict(type="upload", label="Photo", required=True, files=1)
        self.choice = dict(type="list", label="Font", required=True, options=["Block","Script"])

    def test_example(self):
        sample = Path("references/buyer-inputs.md").read_text().split("```json")[1].split("```")[0]
        report = check(json.loads(sample))
        self.assertEqual(report["counts"]["order_form"], {"variations":1,"custom_fields":2})
        self.assertFalse(report["errors"] or report["advice"])

    def test_separate_quotas(self):
        fields = [dict(self.text, label=str(i)) for i in range(5)]
        self.assertFalse(review(*fields, variations=["Size","Color","Style"])["errors"])
        self.assertTrue(review(*fields, self.choice)["errors"])
        self.assertTrue(review(variations=list("abcd"))["errors"])

    def test_digital(self):
        self.assertTrue(review(digital=True, variations=["Size"])["errors"])
        self.assertFalse(review(self.text, digital=True)["errors"])

    def test_addons(self):
        for f in [self.text, self.upload, dict(self.choice, required=False)]:
            self.assertTrue(review(dict(f, addon=True))["errors"])
        self.assertFalse(review(dict(self.text, required=False, addon=True))["errors"])

    def test_length(self):
        self.assertFalse(review(self.text)["errors"])
        for n in [0, True, 7, 1025]:
            self.assertTrue(review(dict(self.text, limit=n))["errors"])

    def test_uploads(self):
        self.assertTrue(review(self.upload, self.upload)["errors"])
        self.assertTrue(review(dict(self.upload, files=11))["errors"])
        self.assertTrue(review(dict(self.upload, labels=["Front","Back"]))["errors"])
        self.assertTrue(review(dict(self.upload, labels=["Front","Back"], files=2))["advice"])

    def test_choices(self):
        self.assertTrue(review(dict(self.choice, options=["Block"," block "]))["advice"])
        self.assertTrue(review(dict(self.choice, options=list(map(str, range(31)))))["errors"])
        self.assertTrue(review(self.choice, variations=["Font"])["advice"])

    def test_invalid(self):
        for field in [dict(self.choice, required="false"), dict(self.text, options=["A"]), None]:
            with self.assertRaises(ValueError):
                review(field)

    def test_modes(self):
        self.assertTrue(review(self.text,fulfillment="instant_download")["errors"])
        self.assertFalse(review(self.upload,fulfillment="digital_made_to_order")["errors"])
        self.assertTrue(review(fulfillment="digital_made_to_order",variations=["Color"])["errors"])
        self.assertTrue(review(fulfillment="physical_stock",digital=True)["errors"])

    def test_paid_text(self):
        for amount in ["0","500.01","-1","0.19","NaN",""]:
            self.assertTrue(review(dict(self.text,required=False,add_on_price=amount),currency="USD")["errors"])
        self.assertFalse(review(dict(self.text,required=False,add_on_price="4.50"),currency="USD")["errors"])

    def test_copy_limits(self):
        for field in [dict(self.text,instructions="x"*121),dict(self.choice,options=["a"*21, "B"]),
                      dict(self.upload,files=3,labels=["Front","Back"]),dict(self.choice,instructions="Choose one")]:
            self.assertTrue(review(field)["errors"])
