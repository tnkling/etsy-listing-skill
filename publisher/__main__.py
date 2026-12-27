"""Run from the repository root with python -m publisher."""
import argparse
import json
from pathlib import Path
import sys

from .api import Client, NOTICE, SERVICE, Stop, login, vault
from .listings import field_preview, add_fields, categories, create, listing, preview, publish, review


def main():
    parser = argparse.ArgumentParser(description="Listing publisher for Etsy sellers. " + NOTICE)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("login", "logout", "shop", "profiles"):
        commands.add_parser(name)
    commands.add_parser("categories").add_argument("query")
    commands.add_parser("drafts").add_argument("--offset", type=int, default=0)
    for name in ("preview", "create", "status", "review", "publish"):
        cmd = commands.add_parser(name)
        if name in ("preview", "create"):
            cmd.add_argument("plan", type=Path)
        else:
            cmd.add_argument("listing_id", type=int)
        if name in ("create", "publish"):
            cmd.add_argument("--confirm", required=True)
        if name == "publish":
            cmd.add_argument("--accept-fee", action="store_true", required=True)
        if name == "review":
            cmd.add_argument("--plan", type=Path, help="Compare saved personalization to a full listing plan")
    for name in ("preview-fields", "add-fields"):
        cmd = commands.add_parser(name)
        cmd.add_argument("listing_id", type=int)
        cmd.add_argument("fields", type=Path)
        if name == "add-fields":
            cmd.add_argument("--confirm", required=True)
            cmd.add_argument("--allow-active", action="store_true")
    args = parser.parse_args()
    op = args.action
    if op == "preview":
        return preview(args.plan)
    if op == "login":
        return login()
    if op == "logout":
        vault().delete_password(SERVICE, "seller")
        return {"removed": "Local keyring entry only. Revoke app access in Etsy separately."}
    client = Client()
    if op == "shop":
        return client.shop
    if op == "categories":
        return categories(client, args.query)
    if op == "profiles":
        return {name: client.call("GET", client.path + "/" + name)
                for name in ("shipping-profiles", "readiness-state-definitions", "policies/return")}
    if op == "drafts":
        page = client.call("GET", client.path + "/listings",
                           params={"state": "draft", "limit": 50, "offset": args.offset})
        return {"count": page.get("count"), "drafts": [
            {k: item.get(k) for k in ("listing_id", "title", "price", "state")}
            for item in page["results"]]}
    if op == "create":
        return create(client, args.plan, args.confirm)
    if op == "status":
        row = listing(client, args.listing_id)
        return {k: row.get(k) for k in ("shop_id", "listing_id", "title", "state", "url")}
    if op == "review":
        return review(client, args.listing_id, args.plan)
    if op == "preview-fields":
        return field_preview(client, args.listing_id, args.fields)
    if op == "add-fields":
        return add_fields(client, args.listing_id, args.fields, args.confirm, args.allow_active)
    return publish(client, args.listing_id, args.confirm, args.accept_fee)


if __name__ == "__main__":
    print(NOTICE, file=sys.stderr)
    try:
        print(json.dumps(main(), indent=2))
    except Stop as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        print(type(exc).__name__ + ": check dependencies, plan, keyring and API response format.",
              file=sys.stderr)
        sys.exit(1)
