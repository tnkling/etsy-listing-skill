# Offline SEO tools

Run from the skill directory with Python 3. No shop login, API calls or extra dependencies. Inputs below are fictional and intentionally short. The scripts review wording, not Etsy rank. Feed them only the relevant fields. Keep evidence and buyer data out of the public listing plan.

## Shortlist vetted phrases

Use this for full optimization and larger pools. First screen each candidate for truthful fit, naturalness and buyer intent. Order candidates by specificity and fit within an evidence tier. Give synonymous phrases the same intent label. For a new item without data, inferred is appropriate.

```sh
python3 scripts/seo.py --select <<'JSON'
{
  "language":"en-US",
  "attributes":["watercolor"],
  "avoid":["instant download","framed"],
  "candidates":[
    {"tag":"pet portraits","intent":"subject","basis":"inferred"},
    {"tag":"pet portrait","intent":"subject","basis":"orders"},
    {"tag":"portrait from photo","intent":"commission","basis":"visits"},
    {"tag":"watercolor","intent":"style","basis":"observed"},
    {"tag":"watercolor dog art","intent":"style","basis":"inferred"},
    {"tag":"instant download","intent":"delivery","basis":"insights"}
  ]
}
JSON
```

For [Marketplace Insights and eRank](keyword-data.md), attach inline reports or add one `--report` file per source. Supply the underlying basis (orders, visits, observed or inferred) and let the selector attach the actual metrics. Within each provider and phrase type, higher positive searches come first. Use the original fit order for ties.

The selector holds invalid, excluded and redundant terms. It prioritizes exact phrases attributed to shop orders, then visits, Etsy Insights observations, eRank estimates, public wording and inferred phrases. Single-word English tags with only public or inferred support go to reserves first. Without reports, the inputs supply all evidence labels. Use the legacy insights label only for an actual verified Etsy observation. A phrase seen in Insights with weak demand should be weighed accordingly before selection. Among eligible phrases it considers additional intents before second choices in an already covered group, preserving order-backed terms first. It returns up to 13 suggestions plus alternates and held terms. Check that each selected phrase beats its best alternate. Override the heuristic when the evidence warrants it. Do not blindly publish a generated list.

## Compare current and proposed copy

```sh
python3 scripts/seo.py <<'JSON'
{
  "language":"en-US",
  "title":"Custom Pet Portrait From Photo, Digital Watercolor",
  "description":"I paint a portrait of your dog from your photo and deliver a digital file after approval.",
  "categories":["Pet Portraits"],
  "attributes":["Watercolor"],
  "tags":["custom pet portrait","portrait from photo","watercolor dog art"],
  "queries":["custom pet portrait from photo","dog portrait"],
  "preserve":["portrait from photo"],
  "avoid":["instant download","framed"]
}
JSON
```

All fields are optional. Pass only verified category names and attributes as separate strings. Provide full buyer phrases in queries and previously valuable accurate wording in preserve. Use avoid for known mismatches. Apply the same context to both versions. The report lists contiguous wording by field, missing words, tag lengths, likely duplicates, selected attribute overlap and possible conflicts. It does not predict search matching. Read negations and long phrases in context. Never add a missing word just to clear a warning. English plural hints require an English language code, are approximate and do not account for every irregular noun. Other languages need manual linguistic review.

## Audit a shop export

Use an [Etsy active listing export](https://help.etsy.com/hc/en-us/articles/360000343508-How-to-Download-Your-Listing-Information) supplied by the seller. Do not use customer order data. Inspect a few rows to confirm the delimiter and naming convention first.

```sh
python3 scripts/seo.py --csv /path/to/listings.csv --language en-US
```

Reads UTF-8 comma-delimited CSV with TITLE and TAGS columns, ignoring other columns. Separate tags with commas within the quoted TAGS cell. Underscores in exported tags are interpreted as spaces. This is a first pass for mechanical issues. Prioritize affected listings for individual review, applying analytics separately if available. The export describes current listing fields and does not establish query performance. The command never writes to the CSV or changes Etsy.
