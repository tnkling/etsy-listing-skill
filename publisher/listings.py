"""Explicit preview -> create private draft -> review -> activate workflow."""
import hashlib
import json
import mimetypes
import os
from pathlib import Path
import re

from scripts.check import check
from .api import need, Stop

CORE = set("title description price quantity taxonomy_id type who_made when_made is_supply should_auto_renew".split())
PHYSICAL = set("shipping_profile_id readiness_state_id return_policy_id item_weight item_length item_width item_height item_weight_unit item_dimensions_unit".split())
OPTIONAL = set("tags materials production_partner_ids shop_section_id is_taxable".split())
DIGITAL = set("bmp doc gif jpeg jpg mobi mov mp3 mpeg pdf png psp rtf stl txt zip epub ibook".split())


def token(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, allow_nan=False).encode()).hexdigest()[:24]


def positive(value):
    return type(value) is int and value > 0


def unique(pairs):
    obj = dict(pairs)
    need(len(obj) == len(pairs), "Duplicate JSON key.")
    return obj


def questions(items):
    need(isinstance(items, list), "personalization must be an array")
    fields, result = [], []
    for item in items:
        kind, label, required = item["type"], item["label"], item["required"]
        need(isinstance(label, str) and 1 <= len(label) <= 45 and label[0].isalnum()
             and type(required) is bool, "Check personalization label and required flag.")
        instructions = item.get("instructions", "")
        need(isinstance(instructions, str) and len(instructions) <= 120 and
             (not instructions or instructions[0].isalnum()), "Check personalization instructions.")
        q = {"question_text": label, "required": required}
        if instructions:
            q["instructions"] = instructions
        if kind == "text":
            q.update(question_type="text_input", max_allowed_characters=item["limit"])
        elif kind == "list":
            need(not instructions and item["options"], "Dropdowns require options and no instructions.")
            q.update(question_type="dropdown", options=[{"label": v} for v in item["options"]])
        elif kind == "upload":
            q.update(question_type="unlabeled_upload", max_allowed_files=item["files"])
            if item.get("labels"):
                need(len(item["labels"]) == item["files"] >= 2, "Check upload labels.")
                q.update(question_type="labeled_upload", options=[{"label": v} for v in item["labels"]])
        else:
            raise Stop("Unknown personalization type.")
        labels = [opt["label"] for opt in q.get("options", [])]
        need(len(set(labels)) == len(labels) and all(len(v) <= (20 if kind == "list" else 45)
                                                    for v in labels), "Check option lengths and uniqueness.")
        fields.append({k: v for k, v in item.items() if k != "instructions"})
        need("addon" not in item and "example" not in item, "Add-ons and examples are not API settings here.")
        result.append(q)
    report = check({"order_form": {"fields": fields}})
    need(not report["errors"], str(report["errors"]))
    return result


def preview(path):
    plan = json.loads(path.read_text(encoding="utf8"), object_pairs_hook=unique)
    need(isinstance(plan, dict) and set(plan) <= {"shop_id", "currency", "listing", "images", "files",
                                                 "personalization"}, "Unknown plan field.")
    need(positive(plan["shop_id"]) and re.fullmatch("[A-Z]{3}", plan["currency"]), "Check shop ID and currency.")
    row = plan["listing"]
    need(CORE <= set(row) <= CORE | PHYSICAL | OPTIONAL, "Missing or unsupported listing fields.")
    need(row["type"] in ("physical", "download") and row["who_made"] in
         ("i_did", "collective", "someone_else"), "Check item type and maker.")
    need(isinstance(row["price"], str) and re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,3})?", row["price"])
         and float(row["price"]) > 0, "Use a positive decimal price string in shop currency units.")
    for k in ["title", "description", "when_made"]:
        need(isinstance(row[k], str) and row[k].strip(), f"Missing {k}")
    for k in set(row) & {"is_supply", "should_auto_renew", "is_taxable"}:
        need(type(row[k]) is bool, f"Expected true or false for {k}")
    for k in set(row) & {"quantity", "taxonomy_id", "shipping_profile_id", "readiness_state_id",
                         "shop_section_id", "return_policy_id"}:
        need(positive(row[k]), f"Invalid {k}")
    for k in ("tags", "materials"):
        values = row.get(k, [])
        need(isinstance(values, list) and all(isinstance(v, str) and v.strip() and "," not in v for v in values),
             f"Invalid {k} array")
    need(isinstance(row.get("production_partner_ids", []), list)
         and all(map(positive, row.get("production_partner_ids", []))), "Invalid production partner IDs.")
    files, images = plan.get("files", []), plan.get("images", [])
    need(isinstance(images, list) and isinstance(files, list), "Use image and file arrays.")
    if row["type"] == "physical":
        need(not files and {"shipping_profile_id", "readiness_state_id"} <= set(row),
             "Physical drafts need shipping and readiness profiles and no download files.")
    else:
        need(not PHYSICAL.intersection(row) and len(files) <= 5, "Check digital files or remove physical fields.")
    questions(plan.get("personalization", []))
    assets, alt, seen = [], [], set()
    for kind, records in (("images", images), ("files", files)):
        for rank, entry in enumerate(records, 1):
            if kind == "images":
                need(isinstance(entry, dict) and set(entry) <= {"path", "alt_text"}, "Check image fields.")
                if "alt_text" in entry:
                    alt.append(entry["alt_text"])
                entry = entry["path"]
            source = Path(entry)
            need(not source.is_absolute() and ".." not in source.parts, "Use relative paths within the plan folder.")
            local = path.parent / source
            need(local.is_file() and not local.is_symlink() and path.parent.resolve() in local.resolve().parents,
                 "Asset missing or outside plan folder.")
            name = source.name
            need(name.casefold() not in seen, "Duplicate asset name.")
            seen.add(name.casefold())
            size = local.stat().st_size
            need(size > 0, "Empty file.")
            ext = source.suffix[1:].lower()
            if kind == "files":
                need(size <= 20_000_000 and ext in DIGITAL and re.fullmatch(r"[A-Za-z0-9_.-]{1,70}", name),
                     f"Invalid buyer file: {name}")
            else:
                need(ext in ("jpg", "jpeg", "png", "gif"), "Use JPEG, PNG or GIF listing images.")
            assets.append(dict(kind=kind, rank=rank, path=entry, bytes=size,
                               sha256=hashlib.sha256(local.read_bytes()).hexdigest()))
    report = check({"title": row["title"], "tags": row.get("tags", []), "alt_text": alt})
    need(not report["errors"], str(report["errors"]))
    snapshot = {"plan": plan, "assets": assets}
    return {**snapshot, "advice": report["advice"], "draft_token": token(snapshot)}


def form(row):
    def encode(value):
        if isinstance(value, list):
            return ",".join(map(str, value))
        return str(value).lower() if isinstance(value, bool) else str(value)
    return {k: encode(v) for k, v in row.items() if v != []}


def create(client, path, confirmation):
    data = preview(path)
    plan = data["plan"]
    need(confirmation == data["draft_token"], "Plan or asset changed. Preview again.")
    need(plan["shop_id"] == client.id and plan["currency"] == client.shop["currency_code"],
         "Shop or currency mismatch.")
    journal = path.with_name(path.name + ".receipt.jsonl")
    try:
        handle = os.fdopen(os.open(journal, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w")
    except FileExistsError:
        raise Stop("Receipt exists. Check it and your Etsy drafts. Refusing duplicate creation.") from None
    with handle:
        def record(**event):
            print(json.dumps(event), file=handle, flush=True)
            os.fsync(handle.fileno())
        record(stage="creating", shop_id=client.id, token=confirmation)
        base = client.path + "/listings"
        draft = client.call("POST", base, data=form(plan["listing"]))
        lid = draft.get("listing_id")
        need(positive(lid) and draft.get("shop_id") == client.id and draft.get("state") == "draft",
             "Unexpected create result. Inspect Etsy before any further changes.")
        record(stage="draft", listing_id=lid)
        base += f"/{lid}"
        for asset in data["assets"]:
            source = path.parent / asset["path"]
            payload = source.read_bytes()
            need(hashlib.sha256(payload).hexdigest() == asset["sha256"], "Asset changed after preview.")
            rank, kind = asset["rank"], asset["kind"]
            params = {"rank": str(rank)}
            if kind == "files":
                params["name"] = source.name
            else:
                image = plan["images"][rank - 1]
                if image.get("alt_text"):
                    params["alt_text"] = image["alt_text"]
            record(stage="uploading", kind=kind, rank=rank)
            mime = mimetypes.guess_type(source.name)[0] or "application/octet-stream"
            result = client.call("POST", base + "/" + kind, data=params,
                                 files={kind[:-1]: (source.name, payload, mime)})
            asset_id = result.get("listing_" + kind[:-1] + "_id")
            need(positive(asset_id), "Upload not verified. Inspect the private draft.")
            record(stage="uploaded", kind=kind, rank=rank, asset_id=asset_id)
        if plan.get("personalization"):
            record(stage="personalization")
            result = client.call("POST", base + "/personalization?supports_multiple_personalization_questions=true",
                                 json={"personalization_questions": questions(plan["personalization"])})
            need(len(result.get("personalization_questions", [])) == len(plan["personalization"]),
                 "Verify the draft's personalization settings.")
        record(stage="complete", listing_id=lid)
    return {"shop": client.shop, "listing_id": lid, "state": "draft", "receipt": journal.name,
            "next": "Review this draft and all uploaded assets in Shop Manager."}


def listing(client, lid):
    need(positive(lid), "Invalid listing ID.")
    row = client.call("GET", f"/listings/{lid}")
    need(row.get("listing_id") == lid and row.get("shop_id") == client.id, "Listing or shop mismatch.")
    return row


def review(client, lid):
    row = listing(client, lid)
    need(row["state"] == "draft", "Only drafts may be published. Current state: " + row["state"])
    images = client.call("GET", f"/listings/{lid}/images")["results"]
    fields = (CORE | OPTIONAL | PHYSICAL | {"listing_id", "shop_id", "listing_type", "state",
              "is_personalizable", "has_variations", "last_modified_timestamp", "is_private",
              "language", "is_customizable"}) - {"type"}
    snapshot = {"shop": client.shop, "listing": {k: row[k] for k in fields if k in row},
                "images": [{k: img.get(k) for k in ("listing_image_id", "rank", "alt_text")}
                           for img in images]}
    if row.get("is_personalizable"):
        snapshot["personalization"] = client.call("GET", f"/listings/{lid}/personalization")
    if row.get("has_variations"):
        snapshot["inventory"] = client.call("GET", f"/listings/{lid}/inventory")
    if row["listing_type"] == "download":
        snapshot["files"] = client.call("GET", client.path + f"/listings/{lid}/files")["results"]
    blockers = []
    if not images:
        blockers.append("Add a listing photo.")
    if row["listing_type"] == "download" and not snapshot["files"]:
        blockers.append("Attach the instant download files. Use Shop Manager for made-to-order digital.")
    if row["listing_type"] not in ("physical", "download") or row.get("is_private"):
        blockers.append("Unsupported listing type or private order.")
    money = row["price"]
    if not positive(row.get("quantity")) or not positive(money.get("amount")) or not positive(money.get("divisor")):
        blockers.append("Check quantity and price.")
    if money.get("currency_code") != client.shop["currency_code"]:
        blockers.append("Confirm shop currency.")
    if not row.get("title") or not row.get("description"):
        blockers.append("Incomplete listing text.")
    from decimal import Decimal
    price = str(Decimal(money["amount"]) / Decimal(money["divisor"])) if positive(money.get("divisor")) else None
    return {**snapshot, "display_price": price, "blockers": blockers,
            "publish_token": None if blockers else token(snapshot),
            "notice": "Review actual draft in Shop Manager. Publishing is public and incurs Etsy fees."}


def publish(client, lid, confirmation, accept_fee):
    need(accept_fee and confirmation, "Explicit fee and review confirmation required.")
    status = review(client, lid)
    need(not status["blockers"], str(status["blockers"]))
    need(confirmation == status["publish_token"], "Draft changed or wrong confirmation. Review again.")
    result = client.call("PATCH", client.path + f"/listings/{lid}", data={"state": "active"})
    need(result.get("listing_id") == lid and result.get("shop_id") == client.id,
         "Unconfirmed activation. Check Shop Manager. Do not retry.")
    actual = listing(client, lid)
    need(actual["state"] == "active", "Active status not verified. Check Shop Manager. Do not retry.")
    return {"shop": client.shop, "listing_id": lid, "state": actual["state"], "url": actual.get("url")}


def categories(client, query):
    def walk(nodes, parent):
        for node in nodes:
            path = parent + [node["name"]]
            if query.casefold() in " / ".join(path).casefold():
                yield {"taxonomy_id": node["id"], "category": " / ".join(path)}
            yield from walk(node.get("children") or [], path)
    return list(walk(client.call("GET", "/seller-taxonomy/nodes")["results"], []))
