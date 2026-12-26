"""Check a partial Etsy draft supplied as JSON on standard input."""
import json
import sys
import unicodedata


def review_form(form, errors, advice):
    """Check a partial configuration without collecting buyer records."""
    def names(values, label):
        if not isinstance(values, list) or not all(
                isinstance(x, str) and x.strip() for x in values):
            raise ValueError(f"{label} must be a list of nonempty names")
        keys = [" ".join(x.casefold().split()) for x in values]
        if len(set(keys)) != len(keys):
            advice.append(f"Check repeated {label}")
        return keys

    def bound(field, key, maximum):
        value = field.get(key)
        if key not in field:
            advice.append(f"Confirm {field['label']} {key} before publishing")
        elif type(value) is not int or not 1 <= value <= maximum:
            errors.append(f"{field['label']} {key} must be 1–{maximum}")
        else:
            return value

    if not isinstance(form, dict) or not form or set(form) - {"digital", "variations", "fields"}:
        raise ValueError("Expected order_form with digital, variations or fields")
    if "digital" in form and type(form["digital"]) is not bool:
        raise ValueError("digital must be true or false")
    variations = names(form.get("variations", []), "variations")
    fields = form.get("fields", [])
    if not isinstance(fields, list):
        raise ValueError("fields must be an array")
    if form.get("digital") and variations:
        errors.append("Digital listings cannot use variations")
    if len(variations) > 3:
        errors.append("More than three variations")
    if len(fields) > 5:
        errors.append("More than five custom fields")
    uploads = 0
    labels = []
    extra = {"text": {"limit", "example"}, "list": {"options"}, "upload": {"files", "labels"}}
    for field in fields:
        if not isinstance(field, dict) or field.get("type") not in ("list", "text", "upload"):
            raise ValueError("Expected a text, list or upload field")
        kind = field["type"]
        if set(field) - {"type", "label", "required", "addon"} - extra[kind]:
            raise ValueError(f"Unexpected setting for {kind} field")
        label = field.get("label")
        labels.extend(names([label], "field labels"))
        for key in ("required", "addon"):
            if key in field and type(field[key]) is not bool:
                raise ValueError(f"{key} must be true or false")
        if "required" not in field:
            advice.append(f"Confirm whether {label} is required")
        if field.get("addon") and (kind != "text" or field.get("required") is not False):
            errors.append("Add-on pricing needs an optional text field")
        if kind == "text":
            limit = bound(field, "limit", 1024)
            if "example" in field:
                example = field["example"]
                names([example], "examples")
                if limit and len(example) > limit:
                    errors.append(f"Example for {label} exceeds its character limit")
        elif kind == "list":
            options = names(field.get("options", []), "options for " + label)
            if len(options) > 30:
                errors.append(f"{label} exceeds 30 choices")
            elif len(set(options)) < 2:
                advice.append(f"Confirm there is a real choice for {label}")
        else:
            uploads += 1
            count = bound(field, "files", 10)
            slots = names(field.get("labels", []), "upload labels")
            if count and len(slots) > count:
                errors.append("More upload labels than files allowed")
            if field.get("required") and len(slots) > 1:
                advice.append("Each required upload label needs a file")
    if uploads > 1:
        errors.append("Use only one upload field")
    names(variations + labels, "buyer questions across fields")
    return {"variations": len(variations), "custom_fields": len(fields)}


def check(data):
    errors, advice, counts = [], [], {}
    if not isinstance(data, dict) or not data:
        raise ValueError("Provide an object with title, tags, alt_text or order_form")
    for field, value in data.items():
        if field == "order_form":
            counts[field] = review_form(value, errors, advice)
            continue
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
