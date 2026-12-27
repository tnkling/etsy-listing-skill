"""Explicit preview -> create private draft -> review -> activate workflow."""
import hashlib
import json
import mimetypes
import os
from pathlib import Path
import re

from scripts.check import check
from scripts.seo import audit
from .api import need, Stop
from .custom import delivery, processing, verify_questions, preserve

CORE = set("title description price quantity taxonomy_id type who_made when_made is_supply should_auto_renew".split())
PHYSICAL = set("shipping_profile_id readiness_state_id return_policy_id item_weight item_length item_width item_height item_weight_unit item_dimensions_unit".split())
OPTIONAL = set("tags materials production_partner_ids shop_section_id is_taxable is_customizable".split())
DIGITAL = set("bmp doc gif jpeg jpg mobi mov mp3 mpeg pdf png psp rtf stl txt zip epub ibook".split())


def token(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, allow_nan=False).encode()).hexdigest()[:24]


def positive(value):
    return type(value) is int and value > 0


def unique(pairs):
    obj = dict(pairs)
    need(len(obj) == len(pairs), "Duplicate JSON key.")
    return obj


def questions(items, currency=None):
    need(isinstance(items, list), "personalization must be an array")
    report = check({"order_form": {"fields": items, "currency": currency}})
    need(not report["errors"], str(report["errors"]))
    for warning in report["advice"]:
        need(not warning.startswith(("Check repeated", "Check uppercase", "Confirm there is")), warning)
    result = []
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
            if "add_on_price" in item:
                q["add_on_price"] = float(item["add_on_price"])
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
        need("addon" not in item and "example" not in item, "Use add_on_price for optional text. Keep addon flags and examples out of API settings.")
        result.append(q)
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
    for k in set(row) & {"is_supply", "should_auto_renew", "is_taxable", "is_customizable"}:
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
    mode = delivery(row["type"], row["when_made"])
    need(mode != "digital_made_to_order" or not files,
         "Made-to-order digital products are delivered after purchase. Remove listing download files.")
    need(mode != "instant_download" or not plan.get("personalization"),
         "Use made_to_order for seller-personalized digital work. Self-edit templates need no custom fields.")
    questions(plan.get("personalization", []), plan["currency"])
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
    if mode == "digital_made_to_order":
        report["advice"].append("Confirm custom brief, proof terms, completion time and post-purchase file delivery.")
    if mode == "physical_made_to_order":
        report["advice"].append("Verify that the processing window covers all production steps before shipping.")
    seo = audit({key: row[key] for key in ("title", "description", "tags") if key in row})
    return {**snapshot, "fulfillment": mode, "advice": report["advice"],
            "seo_review": seo, "draft_token": token(snapshot)}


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
    if data["fulfillment"] == "physical_made_to_order":
        profile = processing(client, plan["listing"]["readiness_state_id"])
        need(profile.get("readiness_state") == "made_to_order",
             "Choose a made-to-order processing profile instead of a ready-to-ship profile.")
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
        if plan["listing"]["when_made"] == "made_to_order":
            need(draft.get("listing_type") == plan["listing"]["type"] and
                 draft.get("when_made") == "made_to_order",
                 "Made-to-order delivery unconfirmed. Check the draft ID in the receipt.")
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
            sent = questions(plan["personalization"], plan["currency"])
            save_fields(client, lid, sent)
        record(stage="complete", listing_id=lid)
    return {"shop": client.shop, "listing_id": lid, "state": "draft", "receipt": journal.name,
            "next": "Review this draft and all uploaded assets in Shop Manager."}


def listing(client, lid):
    need(positive(lid), "Invalid listing ID.")
    row = client.call("GET", f"/listings/{lid}")
    need(row.get("listing_id") == lid and row.get("shop_id") == client.id, "Listing or shop mismatch.")
    return row


def save_fields(client, lid, sent):
    target = client.path + f"/listings/{lid}/personalization?supports_multiple_personalization_questions=true"
    result = client.call("POST", target, json={"personalization_questions": sent})
    verify_questions(sent, result, client.shop["currency_code"])
    need(listing(client, lid).get("is_personalizable") is True,
         "Personalization not confirmed. Inspect the listing. Do not retry blindly.")
    saved = client.call("GET", f"/listings/{lid}/personalization")
    verify_questions(sent, saved, client.shop["currency_code"])
    return saved


def field_preview(client, lid, path):
    row = listing(client, lid)
    need(row.get("state") in ("draft", "active") and not row.get("is_private"),
         "Choose a regular draft or active listing.")
    need(row["listing_type"] == "physical" or (row["listing_type"] == "download" and
         row.get("when_made") == "made_to_order"), "Check the listing delivery type before adding fields.")
    need(type(row.get("is_personalizable")) is bool, "Etsy did not confirm personalization status.")
    existing = []
    if row["is_personalizable"]:
        existing = client.call("GET", f"/listings/{lid}/personalization")["personalization_questions"]
        need(existing, "Cannot read existing fields. Do not replace them.")
    config = json.loads(path.read_text(encoding="utf8"), object_pairs_hook=unique)
    need(set(config) == {"personalization"} and config["personalization"],
         "Use a fields-only JSON file with a nonempty personalization array.")
    currency = client.shop["currency_code"]
    combined = preserve(existing, currency) + questions(config["personalization"], currency)
    names = {" ".join(q["question_text"].casefold().split()) for q in combined}
    need(len(names) == len(combined), "Duplicate field label. Inspect the existing form.")
    need(len(combined) <= 5 and sum(q["question_type"].endswith("_upload") for q in combined) <= 1,
         "The combined form exceeds five questions or one upload field.")
    snapshot = {"shop": client.shop, "listing_id": lid, "title": row["title"], "state": row["state"],
                "last_modified": row.get("last_modified_timestamp"), "existing_count": len(existing),
                "combined_questions": combined}
    return {**snapshot, "fields_token": token(snapshot)}


def add_fields(client, lid, path, confirmation, allow_active=False):
    data = field_preview(client, lid, path)
    need(data["fields_token"] == confirmation, "Fields or listing changed. Preview again.")
    need(data["state"] != "active" or allow_active, "Live changes require --allow-active.")
    saved = save_fields(client, lid, data["combined_questions"])
    return {"listing_id": lid, "personalization_enabled": True, "verified_fields": saved}


def review(client, lid, plan_path=None):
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
    if plan_path:
        original = json.loads(plan_path.read_text(encoding="utf8"), object_pairs_hook=unique)
        need(original["shop_id"] == client.id and original["currency"] == client.shop["currency_code"],
             "Original shop or currency does not match.")
        expected = questions(original.get("personalization", []), original["currency"])
        verify_questions(expected, snapshot.get("personalization", {}), original["currency"])
    if row.get("has_variations"):
        snapshot["inventory"] = client.call("GET", f"/listings/{lid}/inventory")
    if row["listing_type"] == "download":
        snapshot["files"] = client.call("GET", client.path + f"/listings/{lid}/files")["results"]
    blockers = []
    if not images:
        blockers.append("Add a listing photo.")
    mode = delivery(row["listing_type"], row.get("when_made"))
    snapshot["fulfillment"] = mode
    if mode == "instant_download" and not snapshot.get("files"):
        blockers.append("Attach instant download files or verify made-to-order status in Shop Manager.")
    if mode == "instant_download" and row.get("is_personalizable"):
        blockers.append("Check instant delivery against seller personalization before publishing.")
    if mode == "digital_made_to_order" and snapshot.get("files") != []:
        blockers.append("Made-to-order digital listings must not deliver an instant file.")
    if row["listing_type"] == "download" and row.get("has_variations"):
        blockers.append("Digital items cannot use inventory variations.")
    if row.get("is_personalizable") and not snapshot["personalization"].get("personalization_questions"):
        blockers.append("Etsy did not return the personalization questions. Inspect checkout.")
    if row["listing_type"] == "physical" and row.get("readiness_state_id"):
        profile = processing(client, row["readiness_state_id"])
        snapshot["processing_profile"] = profile
        if mode == "physical_made_to_order" and profile.get("readiness_state") != "made_to_order":
            blockers.append("Made-to-order production conflicts with the selected processing profile.")
    elif mode == "physical_made_to_order":
        snapshot["processing_notice"] = "Draft API omitted the profile. Confirm processing times in Shop Manager."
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
