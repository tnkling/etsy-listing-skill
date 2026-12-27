import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from scripts.seo import audit, csv_audits, shortlist


def candidate(tag, intent="product", basis="inferred"):
    return {"tag": tag, "intent": intent, "basis": basis}


class TagChoices(unittest.TestCase):
    def test_evidence_over_reordered_variants(self):
        selected = shortlist({"language":"en-US", "candidates":[candidate("weekly diaries"),
            candidate("diary weekly"),candidate("weekly diary",basis="orders")]})
        self.assertEqual(selected["proposed"], ["weekly diary"])
        self.assertEqual(len(selected["held"]),2)

    def test_mismatch_beats_popularity(self):
        selected = shortlist({"avoid":["instant download"], "attributes":["watercolor"],
            "candidates":[candidate("instant download", basis="orders"),
                          candidate("watercolor"),candidate("watercolor pet art")]})
        self.assertEqual(selected["proposed"],["watercolor pet art"])

    def test_shape_and_intent(self):
        pool = [candidate("custom dog portrait", "dog", "orders"),
                candidate("dog art", "dog", "visits")]
        pool += [candidate("subject " + str(i), str(i)) for i in range(12)]
        data = shortlist({"candidates":pool})
        self.assertEqual(len(data["proposed"]),13)
        self.assertEqual(data["proposed"][0], "custom dog portrait")
        self.assertEqual(data["alternates"][0]["tag"], "dog art")

    def test_no_truncation_no_padding(self):
        data = shortlist({"candidates":[candidate("a"*20), candidate("b"*21),
                                      candidate("milk & honey"),candidate("custom dog portrait from photo")]})
        self.assertEqual(data["proposed"],["a"*20])
        self.assertEqual(len(data["held"]),3)

    def test_protect_distinct_order_queries(self):
        result = shortlist({"candidates":[candidate("gift for dad","recipient","orders"),
                                         candidate("gift for father","recipient","orders")]})
        self.assertEqual(len(result["proposed"]),2)

    def test_excluded_plural_and_multiword_preference(self):
        rows = shortlist({"avoid":["frame"], "language":"en", "candidates":[
            candidate("frames"), candidate("decor"), candidate("blue wall decor")]})
        self.assertEqual(rows["proposed"], ["blue wall decor", "decor"])
        self.assertEqual(rows["held"][0]["tag"],"frames")

    def test_invalid_evidence(self):
        with self.assertRaises(ValueError):
            shortlist({"candidates":[candidate("custom name",basis="bestseller")]})

    def test_coverage_separate_words_and_phrases(self):
        result = audit({"tags":["pet portrait", "custom gift"],"queries":["custom pet portrait"],
                        "preserve":["custom pet portrait"]})
        self.assertFalse(result["coverage"][0]["phrase_in"])
        self.assertFalse(result["coverage"][0]["missing_words"])
        self.assertTrue(any("loss" in a for a in result["review"]))
        result = audit({"title":"Custom Pet Portrait from Photo", "preserve":["custom pet portrait"]})
        self.assertEqual(result["coverage"][0]["phrase_in"],["title"])
        self.assertFalse(result["review"])

    def test_title_and_tags_can_overlap(self):
        result = audit({"tags":["leather tote","linen tote"],"title":"Leather Tote","language":"en"})
        self.assertTrue(all(not t["review"] for t in result["slots"]))

    def test_language_scope(self):
        for language, flag in [("fr",False), ("en", True)]:
            result = audit({"tags":["pet portraits","pet portrait"],"language":language})
            self.assertEqual(bool(result["slots"][1]["review"]),flag)

    def test_rewrite_conflict_and_coverage(self):
        data = audit({"description":"A printed card, no instant download.", "tags":["navy blue","blue paper"],
                      "attributes":["Navy blue"],"avoid":["instant download"],"queries":["blue paper envelope"]})
        self.assertTrue(data["slots"][0]["review"])
        self.assertEqual(data["coverage"][0]["missing_words"],["envelope"])
        self.assertTrue(any("negation" in s for s in data["review"]))

    def test_csv_is_read_only(self):
        with TemporaryDirectory() as temp:
            path=Path(temp)/"Listings.csv"
            raw='\ufeffTITLE,DESCRIPTION,TAGS\n"Pet Art, Original","Private\ncopy","pet_art,art_pets"\n'
            path.write_text(raw,encoding="utf8")
            rows=csv_audits(path,"en")
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]["tag_count"],2)
            self.assertTrue(any("plural" in s for s in rows[0]["review"]))
            self.assertNotIn("Private",json.dumps(rows))
            self.assertEqual(path.read_text(encoding="utf8"),raw)

    def test_documented_cli(self):
        text=Path("references/seo-tools.md").read_text(encoding="utf8")
        samples=[chunk.split("\nJSON")[0] for chunk in text.split("<<'JSON'\n")[1:]]
        self.assertEqual(len(samples),2)
        for cmd, sample in zip([["--select"],[]],samples):
            output=subprocess.run([sys.executable,"-B","scripts/seo.py",*cmd],
                                  text=True,input=sample,check=True,capture_output=True)
            result=json.loads(output.stdout)
            if cmd:
                self.assertEqual(result["proposed"],["pet portrait","portrait from photo","watercolor dog art"])
            else:
                self.assertIn("title",result["coverage"][0]["phrase_in"])
