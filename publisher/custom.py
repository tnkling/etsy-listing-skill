"""Check Etsy delivery modes, processing profiles and personalization readback."""
from decimal import Decimal

from .api import need


def delivery(kind, when):
    if kind == "download":
        return "digital_made_to_order" if when == "made_to_order" else "instant_download"
    return "physical_made_to_order" if when == "made_to_order" else "physical_stock"


def processing(client, profile_id):
    need(type(profile_id) is int and profile_id > 0, "Invalid processing profile ID.")
    profile = client.call("GET", client.path + f"/readiness-state-definitions/{profile_id}")
    need(profile.get("shop_id") == client.id and profile.get("readiness_state_id") == profile_id,
         "The physical processing profile does not match this shop and listing.")
    return profile


def verify_questions(sent, response, currency):
    actual = response.get("personalization_questions") or []
    message = "Etsy returned different personalization settings. Inspect the draft before continuing."
    need(len(actual) == len(sent), message)
    for expected, saved in zip(sent, actual):
        for key in ("question_type", "question_text", "required", "max_allowed_characters", "max_allowed_files"):
            need(expected.get(key) == saved.get(key), message)
        need((expected.get("instructions") or "") == (saved.get("instructions") or ""), message)
        need([o["label"] for o in expected.get("options", [])] ==
             [o["label"] for o in saved.get("options") or []], message)
        fee = saved.get("add_on_price")
        if "add_on_price" in expected:
            need(isinstance(fee, dict) and fee.get("currency_code") == currency
                 and isinstance(fee.get("divisor"), int) and fee["divisor"] > 0
                 and fee.get("amount") == Decimal(str(expected["add_on_price"])) * fee["divisor"],
                 "Optional personalization fee not confirmed. Inspect the draft.")
        else:
            need(fee is None, "Unexpected personalization charge. Inspect the draft.")


def preserve(saved, currency):
    """Round-trip existing questions because Etsy replaces the entire form on POST."""
    result = []
    for old in saved:
        kind = old.get("question_type")
        need(kind in ("text_input", "dropdown", "labeled_upload", "unlabeled_upload")
             and old.get("question_id") and type(old.get("required")) is bool
             and old.get("question_text"), "Cannot preserve a question. Edit in Shop Manager.")
        item = {key: old[key] for key in ("question_id", "question_type", "question_text", "required")}
        for key in ("instructions", "max_allowed_characters", "max_allowed_files"):
            if old.get(key):
                item[key] = old[key]
        if kind in ("labeled_upload", "dropdown"):
            options = old.get("options")
            need(options and all(o.get("option_id") and o.get("label") for o in options),
                 "Cannot preserve existing option IDs. Edit in Shop Manager.")
            item["options"] = [{"option_id": o["option_id"], "label": o["label"]} for o in options]
        fee = old.get("add_on_price")
        if fee is not None:
            need(kind == "text_input" and old["required"] is False and fee.get("currency_code") == currency
                 and fee.get("amount", 0) > 0 and fee.get("divisor", 0) > 0,
                 "Cannot preserve the existing fee. Edit in Shop Manager.")
            item["add_on_price"] = fee["amount"] / fee["divisor"]
        result.append(item)
    verify_questions(result, {"personalization_questions": saved}, currency)
    return result
