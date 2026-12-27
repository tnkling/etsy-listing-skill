"""Fixed-origin Etsy Open API v3 transport and local OAuth sign-in."""
import base64
import getpass
import hashlib
import json
import os
import secrets
import sys
import time
from urllib.parse import parse_qs, urlencode, urlsplit

import requests

ROOT = "https://api.etsy.com/v3"
SERVICE = "listing-skill-for-etsy"
SCOPES = "shops_r listings_r listings_w"
NOTICE = ("The term 'Etsy' is a trademark of Etsy, Inc. This Application uses Etsy's API, "
          "but is not endorsed or certified by Etsy.")


class Stop(Exception):
    """A short, safe message for the operator."""


def need(ok, message):
    if not ok:
        raise Stop(message)


def request(method, path, **kwargs):
    # No automatic redirects, implicit netrc credentials, retries or raw error dumps.
    try:
        with requests.Session() as session:
            session.trust_env = False
            result = session.request(method, ROOT + path, allow_redirects=False,
                                     timeout=(10, 90), **kwargs)
            if not 200 <= result.status_code < 300:
                status = result.status_code
                hint = {400: "Check fields, category and profile requirements.",
                        401: "Reconnect with login or replace the expired token.",
                        403: "Check seller app approval, shop ownership and scopes.",
                        404: "Check resource ID and access.",
                        409: "Check for conflicting shop changes.",
                        429: "Rate limited. Stop and check Etsy before continuing."}
                raise Stop(f"HTTP {status} on {method} {path.split('?')[0]}. " +
                           hint.get(status, "Check Shop Manager before retrying."))
            data = result.json()
            need(isinstance(data, dict), "Unexpected API response. Verify the shop state.")
            return data
    except (requests.RequestException, ValueError) as exc:
        raise Stop(f"{type(exc).__name__} on {method}. Outcome unknown. Check Shop Manager.") from None


def vault():
    import keyring
    backend = keyring.get_keyring()
    allowed = {"keyring.backends.macOS", "keyring.backends.Windows",
               "keyring.backends.SecretService", "keyring.backends.kwallet"}
    if backend.__class__.__module__ == "keyring.backends.chainer":
        backend = backend.backends[0]
    need(backend.__class__.__module__ in allowed, "Use a supported OS keyring or environment credentials.")
    return backend


def callback(url, redirect, state):
    parsed = urlsplit(url)
    params = parse_qs(parsed.query)
    need(url.partition("?")[0] == redirect and not parsed.fragment and
         params.get("state") == [state] and len(params.get("code", [])) == 1 and
         "error" not in params, "Authorization declined or callback mismatch. Restart login.")
    return params["code"][0]


def exchange(key, secret, fields):
    tokens = request("POST", "/public/oauth/token", data={"client_id": key, **fields},
                     headers={"x-api-key": key + ":" + secret})
    need(tokens.get("access_token") and tokens.get("refresh_token"), "Missing OAuth tokens.")
    return {"key": key, "secret": secret, "access": tokens["access_token"],
            "refresh": tokens["refresh_token"], "expires": time.time() + int(tokens["expires_in"])}


def login():
    need(sys.stdin.isatty(), "Run login personally in a private interactive terminal.")
    store = vault()
    key = getpass.getpass("Etsy app keystring: ").strip()
    secret = getpass.getpass("App shared secret: ").strip()
    redirect = input("Registered HTTPS callback URL you control (no query): ").strip()
    parsed = urlsplit(redirect)
    need(key and secret and parsed.scheme == "https" and parsed.hostname and
         not parsed.username and "?" not in redirect and "#" not in redirect, "Invalid login settings.")
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    state = secrets.token_urlsafe(32)
    print("Open this address in your browser and authorize only your own shop:")
    print("https://www.etsy.com/oauth/connect?" + urlencode({
        "response_type": "code", "client_id": key, "redirect_uri": redirect,
        "scope": SCOPES, "state": state, "code_challenge": challenge, "code_challenge_method": "S256"}))
    url = getpass.getpass("Paste the complete redirected URL here only (hidden): ").strip()
    code = callback(url, redirect, state)
    data = exchange(key, secret, {"grant_type": "authorization_code", "redirect_uri": redirect,
                                  "code": code, "code_verifier": verifier})
    store.set_password(SERVICE, "seller", json.dumps(data))
    return {"connected": True, "next": "Use shop to verify identity. Environment credentials take precedence."}


def credentials():
    values = [os.environ.get("ETSY_" + name) for name in ("KEYSTRING", "SHARED_SECRET", "ACCESS_TOKEN")]
    if any(values):
        need(all(values), "Set all three environment credentials or unset them for keyring login.")
        return values
    store = vault()
    saved = store.get_password(SERVICE, "seller")
    need(saved, "No credentials. Run python -m publisher login in your private terminal.")
    data = json.loads(saved)
    if time.time() + 120 >= data["expires"]:
        data = exchange(data["key"], data["secret"], {"grant_type": "refresh_token",
                                                      "refresh_token": data["refresh"]})
        store.set_password(SERVICE, "seller", json.dumps(data))
    return data["key"], data["secret"], data["access"]


class Client:
    def __init__(self):
        key, secret, token = credentials()
        self.headers = {"x-api-key": key + ":" + secret, "Authorization": "Bearer " + token}
        me = self.call("GET", "/users/me")
        self.id = me.get("shop_id")
        need(type(self.id) is int and self.id > 0, "No seller shop found.")
        self.path = f"/shops/{self.id}"
        shop = self.call("GET", self.path)
        need(shop.get("shop_id") == self.id and shop.get("user_id") == me.get("user_id")
             and me.get("user_id"), "Shop owner mismatch.")
        self.shop = {k: shop[k] for k in ("shop_id", "shop_name", "currency_code", "is_vacation")}

    def call(self, method, path, **kwargs):
        return request(method, "/application" + path, headers=self.headers, **kwargs)
