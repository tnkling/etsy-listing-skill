"""Offline Etsy search copy audit. No API, search-volume estimates or shop writes."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re
import sys
import unicodedata


if __package__:
    from .check import check
    from . import keywords
else:
    from check import check
    import keywords


def words(text):
    clean = unicodedata.normalize("NFC", text).lower().replace("’", "'").replace("‘", "'")
    return tuple(re.findall(r"[^\W_]+(?:'[^\W_]+)*", clean, re.UNICODE))


def root(word, language):
    """Conservative English plural heuristic, not Etsy's matching algorithm."""
    if language.lower().split("-")[0] != "en" or not word.isascii() or not word.isalpha():
        return word
    if word in {"series", "species", "canvas", "glass", "business", "dress", "news", "christmas", "brass"}:
        return word
    if word == "canvases":
        return "canvas"
    if len(word) > 4 and word.endswith("ies") and word not in {"cookies", "brownies", "movies"}:
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith(("ches", "shes", "xes", "sses", "zzes")):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "is", "us", "ous", "ics")):
        return word[:-1]
    return word


def signature(text, language):
    return tuple(sorted(root(w, language) for w in words(text)))


def contains(tokens, phrase):
    n = len(phrase)
    return bool(n) and any(tokens[i:i+n] == phrase for i in range(len(tokens) - n + 1))


def covers(tokens, phrase, language):
    return contains(tuple(root(w, language) for w in tokens),
                    tuple(root(w, language) for w in phrase))


def strings(data, key):
    values = data.get(key, [])
    if not isinstance(values, list) or not all(isinstance(v, str) and v.strip() for v in values):
        raise ValueError(f"{key} must be a list of nonblank strings")
    return values


def audit(data):
    if not isinstance(data, dict) or not data:
        raise ValueError("Supply an SEO audit object")
    text_keys = {"title", "description", "language"}
    allowed = text_keys | {"tags", "categories", "attributes", "queries", "preserve", "avoid"}
    if set(data) - allowed:
        raise ValueError("Unknown audit fields: " + ", ".join(sorted(set(data) - allowed)))
    if any(not isinstance(data.get(k, ""), str) for k in text_keys):
        raise ValueError("Expected plain text for title, description and language")
    title, description = data.get("title", ""), data.get("description", "")
    lang = data.get("language", "")
    tags = strings(data, "tags")
    issues, coverage, slots = [], [], []
    fields = {"title": title, "description": description}
    for key in ("categories", "attributes"):
        for i, value in enumerate(strings(data, key), 1):
            fields[f"{key} {i}"] = value
    metadata = {words(v) for k, v in fields.items() if k not in text_keys}
    if "tags" in data or "title" in data:
        checked = check({key: data[key] for key in ("title", "tags") if key in data})
        issues.extend(err for err in checked["errors"] if "punctuation" in err)
    prior = {}
    for i, tag in enumerate(tags, 1):
        key = words(tag)
        sig = signature(tag, lang)
        flags = []
        if len(tag) > 20:
            flags.append("over 20 characters")
        if len(key) == 1 and lang.lower().startswith("en"):
            flags.append("consider a specific multiword phrase")
        if key in metadata:
            flags.append("already covered by selected category or attribute")
        if sig in prior:
            flags.append(f"same words or likely plural as tag {prior[sig]}")
        else:
            prior[sig] = i
        fields[f"tag {i}"] = tag
        if flags:
            issues.extend(f"Tag {i} ({tag}): {flag}" for flag in flags)
        slots.append({"tag":tag, "characters":len(tag), "review":flags})
    if "tags" in data and len(tags) != 13:
        issues.append(f"{len(tags)} of 13 tags. Use relevant slots only." if len(tags) < 13
                      else "More than 13 tags")
    if "title" in data:
        if not title.strip():
            issues.append("Missing title")
        if len(title) > 140:
            issues.append("Title exceeds 140 characters")
        if len(title.split()) >= 15:
            issues.append("Consider a shorter title for readability")
        if lang.lower().split("-")[0] == "en":
            counts = Counter(root(w, lang) for w in words(title)
                             if len(w) > 2 and w not in {"and","for","the","with","from","your","into"})
            repeats = [w for w, n in counts.items() if n > 1]
            if repeats:
                issues.append("Check repeated title terms: " + ", ".join(repeats))
    tokenized = {k: words(v) for k, v in fields.items() if v}
    all_roots = {root(w, lang) for tokens in tokenized.values() for w in tokens}
    protected = strings(data, "preserve")
    for phrase in dict.fromkeys(strings(data, "queries") + protected):
        target = words(phrase)
        if not target:
            raise ValueError("Use meaningful query phrases")
        hits = [k for k, v in tokenized.items() if contains(v, target)]
        missing = [w for w in target if root(w, lang) not in all_roots]
        coverage.append({"query":phrase, "phrase_in":hits, "missing_words":missing})
        if phrase in protected and not hits:
            issues.append(f"Check loss of a previously useful phrase: {phrase}")
    for phrase in strings(data, "avoid"):
        match = [name for name, value in tokenized.items() if covers(value, words(phrase), lang)]
        if match:
            issues.append(f"Review excluded wording '{phrase}' in {', '.join(match)} (check negation)")
    return {"slots":slots, "coverage":coverage, "review":issues}


def shortlist(data):
    """Diversify already-vetted phrases. The caller supplies evidence and buyer intent."""
    priority = ("orders", "visits", "insights", "erank", "observed", "inferred")
    if not isinstance(data, dict) or set(data) - {"language","candidates","categories","attributes","avoid","reports"}:
        raise ValueError("Expected a candidate pool with optional language, categories, attributes, avoid and reports")
    pool = data.get("candidates")
    lang = data.get("language", "")
    if not isinstance(pool, list) or not pool or not isinstance(lang, str):
        raise ValueError("Supply a nonempty candidate list and optional language string")
    already = {words(v) for v in strings(data,"categories") + strings(data,"attributes")}
    avoid = [words(v) for v in strings(data,"avoid")]
    if any(not phrase for phrase in avoid):
        raise ValueError("Use words for excluded phrases")
    metrics = keywords.index_reports(data.get("reports", []))
    matched = set()
    eligible, held = [], []
    for candidate in pool:
        if not isinstance(candidate, dict) or set(candidate) != {"tag", "intent", "basis"}:
            raise ValueError("Each candidate needs tag, intent and basis")
        tag, intent, basis = (candidate[key] for key in ("tag", "intent", "basis"))
        if not all(isinstance(v, str) and v.strip() for v in (tag, intent)) or basis not in priority:
            raise ValueError("Invalid tag, intent or evidence basis")
        if (metrics and basis == "insights") or basis == "erank":
            raise ValueError("Supply the underlying candidate basis and attach keyword data via reports")
        tag = " ".join(tag.split()).replace("’", "'").replace("‘", "'")
        row = {"tag":tag, "intent":" ".join(intent.split()).casefold(), "basis":basis}
        phrase = keywords.key(tag)
        if phrase in metrics:
            matched.add(phrase)
            row["evidence"] = metrics[phrase]
        for source, label in (("etsy", "insights"), ("erank", "erank")):
            observation = row.get("evidence", {}).get(source)
            if observation and (keywords.number(observation["searches"]) or 0) > 0:
                if priority.index(label) < priority.index(row["basis"]):
                    row["basis"] = label
                break
        errors = check({"tags":[tag]})["errors"]
        if errors or not words(tag):
            held.append({**row, "reason":"invalid tag or over 20 characters"})
        elif any(covers(words(tag), bad, lang) for bad in avoid):
            held.append({**row, "reason":"excluded wording"})
        elif words(tag) in already:
            held.append({**row, "reason":"selected category or attribute already supplies this phrase"})
        else:
            eligible.append(row)
    # Order within a source only. Never blend Etsy counts and eRank averages.
    def preference(row):
        single = lang.lower().split("-")[0] == "en" and len(words(row["tag"])) == 1
        source = {"insights":"etsy", "erank":"erank"}.get(row["basis"])
        observation = row.get("evidence", {}).get(source, {})
        searches = keywords.number(observation.get("searches"))
        return (priority.index(row["basis"]), single, -(searches or 0))
    eligible.sort(key=preference)
    seen, used, selected, reserves = set(), set(), [], []
    for row in eligible:
        sig = signature(row["tag"], lang)
        if sig in seen:
            held.append({**row, "reason":"reordered or likely plural duplicate"})
            continue
        seen.add(sig)
        if ((row["intent"] in used and row["basis"] != "orders") or
                (preference(row)[1] and row["basis"] in ("observed", "inferred"))):
            reserves.append(row)
        else:
            selected.append(row)
            used.add(row["intent"])
    ranked = selected + reserves
    result = {"proposed":[r["tag"] for r in ranked[:13]], "selected":ranked[:13],
              "alternates":ranked[13:], "held":held}
    if metrics:
        result["unmatched_queries"] = [row for phrase, group in metrics.items()
                                       if phrase not in matched for row in group.values()]
    return result


def csv_audits(path, language):
    """Accept TITLE and TAGS from a seller's listing export."""
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        keys = {k.strip().lower(): k for k in reader.fieldnames or []}
        if not {"title", "tags"} <= keys.keys():
            raise ValueError("Expected TITLE and TAGS columns in a comma-delimited CSV")
        rows = []
        for n, row in enumerate(reader, 2):
            if None in row or row.get(keys["tags"]) is None:
                raise ValueError(f"Check delimiter or quotes at record {n}")
            title = row[keys["title"]]
            tags = [v.strip().replace("_", " ") for v in row[keys["tags"]].split(",") if v.strip()]
            result = audit({"title": title, "tags": tags, "language":language})
            rows.append({"record":n, "title":title, "tag_count":len(tags), "review":result["review"]})
        return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--select", action="store_true", help="Shortlist vetted candidates supplied as JSON")
    mode.add_argument("--csv", type=Path, help="Read a seller-provided listing export")
    parser.add_argument("--report", action="append", type=Path, default=[],
                        help="Add a keywords.py report to --select (once per provider)")
    parser.add_argument("--language", default="", help="CSV language, e.g. en-US")
    args = parser.parse_args()
    try:
        if args.report and not args.select:
            raise ValueError("--report requires --select")
        if args.csv:
            report = csv_audits(args.csv, args.language)
        else:
            task = shortlist if args.select else audit
            data = json.load(sys.stdin)
            if args.report:
                if not isinstance(data, dict) or "reports" in data:
                    raise ValueError("Use either --report files or inline reports")
                data["reports"] = [json.loads(path.read_text(encoding="utf-8-sig"))
                                   for path in args.report]
            report = task(data)
        print(json.dumps(report, ensure_ascii=False, indent=2))
    except (ValueError, OSError, csv.Error) as exc:
        sys.exit(str(exc))
