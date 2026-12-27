"""Offline fixtures only. No eRank quota or Etsy account needed."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from scripts.keywords import index_reports, number, prepare, read_file
from scripts.seo import shortlist


DAY = "2026-05-02"


def report(source, *pairs):
    return prepare(source, "usa", DAY, [{"query":q, "searches":n} for q, n in pairs])


def candidate(tag, basis="inferred"):
    return {"tag":tag, "intent":tag, "basis":basis}


class KeywordReports(unittest.TestCase):
    def test_connector_display_only(self):
        raw = {"term":"puppy portrait", "avg_searches":{"value":"1,250","order_value":99},
               "avg_clicks":{"value":1333}, "ctr":{"value":"107","suffix":"%"},
               "competition":{"value":"<20","order_value":10}, "search_trend":[{"google_usa":5000}]}
        row = prepare("erank","usa", DAY, raw)["rows"][0]
        self.assertEqual(row, {"query":"puppy portrait","searches":"1,250","clicks":1333,
                               "ctr":"107%","listings":"<20"})
        raw["avg_searches"] = {"value":"1.2","suffix":"K"}
        self.assertEqual(prepare("erank","usa", DAY, raw)["rows"][0]["searches"], "1.2K")
        raw["avg_searches"] = {"order_value":99}
        with self.assertRaises(ValueError):
            prepare("erank","usa", DAY, raw)

    def test_counts_respect_source_and_shop(self):
        etsy = report("etsy", ("blue bowls", 200), ("blue plates", "1.2K"))
        erank = report("erank", ("blue bowls", 8300), ("blue ceramics", 9000),
                       ("blue mugs", 10000))
        data = shortlist({"candidates":[candidate("blue ceramics"),candidate("blue bowls"),
            candidate("blue plates"),candidate("blue cups","orders"), candidate("blue mugs"),
            candidate("blue pots","visits")], "reports":[erank, etsy]})
        self.assertEqual(data["proposed"], ["blue cups","blue pots","blue plates",
                                            "blue bowls","blue mugs","blue ceramics"])
        evidence = data["selected"][3]["evidence"]
        self.assertEqual(evidence["etsy"]["searches"], 200)
        self.assertEqual(evidence["erank"]["searches"], 8300)
        self.assertNotEqual(evidence["etsy"]["period"], evidence["erank"]["period"])

    def test_missing_and_zero_are_distinct(self):
        values = [0, None, "Unknown", "—", "<20", "N/A", "plan_limited", "usage_limited"]
        pairs = [("tag "+str(i), v) for i, v in enumerate(values)]
        result = shortlist({"candidates":[candidate(t) for t, _ in pairs],
                           "reports":[report("erank", *pairs)]})
        self.assertEqual([v["evidence"]["erank"]["searches"] for v in result["selected"]], values)
        self.assertTrue(all(v["basis"] == "inferred" for v in result["selected"]))
        self.assertEqual(number(0), 0)
        self.assertIsNone(number("<20"))

    def test_relevance_and_coverage(self):
        tags = ["instant download","blue","blue card","custom cat portrait","cat drawing"]
        result = shortlist({"avoid":["instant download"], "attributes":["blue"],
            "candidates":[candidate(t) for t in tags], "reports":[report("etsy",
                ("instant download", 2000), ("blue", 50000), ("Blue   CARD", 30),
                ("custom cat portrait from photo", 700), ("cat-drawing", 7))]})
        self.assertEqual(result["proposed"],tags[2:])
        self.assertNotIn("evidence",result["selected"][1])
        self.assertNotIn("evidence",result["selected"][2])
        self.assertEqual(len(result["unmatched_queries"]),2)
        self.assertEqual(len(result["held"]),2)

    def test_market_period_duplicates_and_bad_counts(self):
        valid = report("erank", ("art print", 1))
        other = report("etsy", ("art print", 1))
        for items in ([valid, valid], [valid, dict(other,market="gbr")],
                      [dict(valid,period="yesterday")], [dict(valid,as_of="unknown")],
                      [dict(valid,rows=[])], [dict(valid,source="google")]):
            with self.assertRaises(ValueError):
                index_reports(items)
        with self.assertRaises(ValueError):
            report("etsy", ("art print",0), ("ART PRINT",1))
        for invalid in ["1,2", "-1", "20%", "1.200", True, "5-10", "1e5"]:
            with self.assertRaises(ValueError):
                number(invalid)

    def test_malformed_and_masked(self):
        for raw in [{"status":"no_data","keywords":[]}, {"term":"blue","google_searches":4},
                    {"query":"blue","searches":8,"status":"plan_limited"},
                    {"marketplace":"amazon","query":"blue","searches":8},
                    {"country":"gbr","term":"blue","avg_searches":4}]:
            with self.assertRaises(ValueError):
                prepare("erank","usa",DAY,raw)
        with self.assertRaises(ValueError):
            shortlist({"candidates":[candidate("dog art","erank")]})

    def test_csv_round_trip(self):
        with TemporaryDirectory() as tmp:
            files = []
            for source, contents in [
                    ("etsy",'\ufeffSearch term,Searches,Listings\nDog Art,"1,025",3300\n'),
                    ("erank",'Keyword,Avg. Searches,Avg. Clicks,Avg. CTR,Etsy Competition,Google Searches\n'
                     'dog art,10,12,120%,3000,999999\n')]:
                path = Path(tmp)/(source+".csv")
                path.write_text(contents, encoding="utf-8")
                cmd = [sys.executable,"-B","scripts/keywords.py","--source",source,
                       "--market","usa","--as-of",DAY,str(path)]
                raw = subprocess.check_output(cmd,text=True)
                self.assertNotIn("999999",raw)
                target = path.with_suffix(".json")
                target.write_text(raw,encoding="utf-8")
                files.extend(["--report",str(target)])
            data = json.dumps({"candidates":[candidate("dog art")]})
            cmd = [sys.executable,"-B","scripts/seo.py","--select",*files]
            result = json.loads(subprocess.check_output(cmd,input=data,text=True))
            row = result["selected"][0]
            self.assertEqual(row["basis"],"insights")
            self.assertEqual(row["evidence"]["erank"]["ctr"],"120%")
            self.assertEqual(row["evidence"]["etsy"]["searches"],"1,025")
            self.assertEqual(result["proposed"],["dog art"])
            for bad in ["query,searches,searches\nart,100,9","query,searches\nart"]:
                path.write_text(bad, encoding="utf-8")
                with self.assertRaises(ValueError):
                    read_file(path)

    def test_csv_market_mismatch(self):
        for key, value in [("Country","can"), ("Marketplace","Google")]:
            with self.assertRaises(ValueError):
                prepare("erank","usa",DAY,[{"Keyword":"art","Avg. Searches":"30",key:value}])

    def test_documented_example(self):
        doc = Path("references/keyword-data.md").read_text(encoding="utf-8")
        data = json.loads(doc.split("<<'JSON'\n")[1].split("\nJSON")[0])
        result = shortlist(data)
        self.assertEqual(result["proposed"][0],"custom pet portrait")
        self.assertEqual(result["selected"][1]["evidence"]["erank"]["status"],"plan_limited")
        self.assertEqual(result["selected"][1]["basis"],"observed")
        self.assertEqual(result["unmatched_queries"][0]["query"],"pet portrait from photo")
