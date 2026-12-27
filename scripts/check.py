"""Check a partial Etsy draft supplied as JSON on standard input."""
import json
import re
from decimal import Decimal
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

    if not isinstance(form, dict) or not form or set(form) - {"digital", "variations", "fields", "fulfillment", "currency"}:
        raise ValueError("Expected order_form with digital, variations or fields")
    if "digital" in form and type(form["digital"]) is not bool:
        raise ValueError("digital must be true or false")
    variations = names(form.get("variations", []), "variations")
    fields = form.get("fields", [])
    if not isinstance(fields, list):
        raise ValueError("fields must be an array")
    mode = form.get("fulfillment")
    if mode is not None:
        if mode not in ("instant_download", "digital_made_to_order", "physical_made_to_order", "physical_stock"):
            raise ValueError("Unknown fulfillment mode")
        is_digital = mode in ("instant_download", "digital_made_to_order")
        if "digital" in form and is_digital != form["digital"]:
            errors.append("Delivery type conflicts with fulfillment mode")
        if mode == "instant_download" and fields:
            errors.append("Use made-to-order for seller customization. Self-edit templates need no seller input.")
        if mode == "digital_made_to_order" and not fields:
            advice.append("Confirm how the seller receives the custom brief before production")
    else:
        is_digital = form.get("digital")
    if is_digital and variations:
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
        if set(field) - {"type", "label", "required", "addon", "instructions", "add_on_price"} - extra[kind]:
            raise ValueError(f"Unexpected setting for {kind} field")
        label = field.get("label")
        labels.extend(names([label], "field labels"))
        instructions = field.get("instructions", "")
        if not isinstance(instructions, str):
            raise ValueError("Expected text instructions")
        if kind == "list" and instructions:
            errors.append(f"Put guidance for {label} in the description, not in dropdown instructions")
        for text, cap in ((label, 45), (instructions, 120)):
            if text and (len(text) > cap or not text[0].isalnum()):
                errors.append(f"Check {label} field title or instructions (45 / 120 characters, alphanumeric start)")
            if len(re.findall(r"(?<!\w)[A-Z]{3,}", text)) > 1:
                advice.append(f"Check uppercase words in {label} before API submission")
        if "add_on_price" in field:
            price = field["add_on_price"]
            if (not isinstance(price, str) or not re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,3})?", price)
                    or Decimal(price) <= 0):
                errors.append("Use a positive decimal string for add_on_price")
            elif form.get("currency") == "USD" and not Decimal("0.20") <= Decimal(price) <= 500:
                errors.append("USD add-on price must be between 0.20 and 500")
            if field.get("addon") is False:
                errors.append("An add-on price conflicts with addon=false")
        for key in ("required", "addon"):
            if key in field and type(field[key]) is not bool:
                raise ValueError(f"{key} must be true or false")
        if "required" not in field:
            advice.append(f"Confirm whether {label} is required")
        if (field.get("addon") or "add_on_price" in field) and (kind != "text" or field.get("required") is not False):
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
            if any(len(v) > 20 for v in field.get("options", [])):
                errors.append(f"{label} dropdown labels cannot exceed 20 characters")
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
            if slots and (len(slots) < 2 or (count and len(slots) != count)):
                errors.append("Use no labels for a single file or match one label per file for multiple uploads")
            if any(len(v) > 45 for v in field.get("labels", [])):
                errors.append("Upload labels cannot exceed 45 characters")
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
