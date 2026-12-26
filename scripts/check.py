"""Check a partial Etsy draft supplied as JSON on standard input."""
import json
import sys
import unicodedata


def check(data):
    errors, advice, counts = [], [], {}
    if not isinstance(data, dict) or not data:
        raise ValueError("Provide an object with title, tags or alt_text")
    for field, value in data.items():
        if field not in ("title", "tags", "alt_text"):
            raise ValueError(f"Unknown field {field}")
        if field == "title":
            value = [value]
        if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
            raise ValueError("Expected title string and arrays of strings for tags and alt_text")
        limit = {"title": 140, "tags": 20, "alt_text": 250}[field]
        counts[field] = [len(x) for x in value]
        if field == "tags":
            counts["tag_count"] = len(value)
            if len(value) > 13:
                errors.append("More than 13 tags")
            elif len(value) < 13:
                advice.append("Unused tag slots. Add only relevant phrases.")
        seen = set()
        phrases = {}
        for i, item in enumerate(value, 1):
            label = f"{field} {i}"
            if not item.strip() or len(item) > limit:
                errors.append(f"{label} must be 1–{limit} characters with visible text")
            if field == "title" and len(item.split()) >= 15:
                advice.append("Consider shortening the title to under 15 words")
            if field == "tags":
                key = " ".join(unicodedata.normalize("NFC", item).casefold().split()).replace("’", "'")
                if key in seen:
                    advice.append(f"{label} repeats another tag")
                words = key.replace("-", " ").split()
                if words and key not in seen:
                    signature = tuple(sorted(words))
                    for prior, index in phrases.items():
                        if signature == prior or (min(len(prior), len(words)) >= 2 and
                                                  (set(prior) <= set(words) or set(words) <= set(prior))):
                            advice.append(f"Review overlap between tags {index} and {i}")
                    phrases[signature] = i
                seen.add(key)
                if key.startswith(("-", "'")) or any(
                    not (c.isalnum() or c in " -'’" or unicodedata.category(c).startswith("M"))
                    for c in item
                ):
                    errors.append(f"{label} has unsupported punctuation or characters")
    return dict(counts=counts, errors=errors, advice=advice)


if __name__ == "__main__":
    try:
        result = check(json.load(sys.stdin))
    except ValueError as exc:
        sys.exit(f"Invalid input: {exc}")
    print(json.dumps(result, ensure_ascii=False))
    sys.exit(int(bool(result["errors"])))
