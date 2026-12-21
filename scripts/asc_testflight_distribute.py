#!/usr/bin/env python3
"""
Automates App Store Connect TestFlight distribution:
1. Finds the app (com.gskovboy.neonkosu) and its external TestFlight beta group.
2. Adds configured external beta testers to that group (idempotent).
3. Finds the target (or latest valid) build, waiting if still PROCESSING.
4. Ensures export compliance (usesNonExemptEncryption=false) and "What to Test" notes.
5. Attaches the build to the external beta group and submits for Beta App Review.
"""

import argparse
import base64
import json
import os
import sys
import time
import jwt
import requests

API_BASE = "https://api.appstoreconnect.apple.com/v1"
DEFAULT_BUNDLE_ID = "com.gskovboy.neonkosu"
DEFAULT_WHATS_NEW_TR = (
    "Tam ekran 3D pist görünümü, iPhone için büyütülmüş adaptif ana menü, "
    "iyileştirilmiş Hoverboard/Nitro buton yerleşimi ve genel kararlılık geliştirmeleri."
)
DEFAULT_WHATS_NEW_EN = (
    "Full-screen 3D neon highway perspective, adaptive iPhone main menu, "
    "refined HUD button spacing, and stability improvements."
)

DEFAULT_TESTERS = [
    {"email": "tatildeyizhayal@hotmail.com", "firstName": "Emre", "lastName": "İnce"},
    {"email": "Kaptan@kabahasanoglu.com", "firstName": "Kaptan", "lastName": "Kabahasanoğlu"},
]


def make_jwt(key_id: str, issuer_id: str, private_key_pem: str) -> str:
    now = int(time.time())
    payload = {
        "iss": issuer_id,
        "iat": now - 30,
        "exp": now + 900,
        "aud": "appstoreconnect-v1",
    }
    return jwt.encode(payload, private_key_pem, algorithm="ES256", headers={"kid": key_id, "typ": "JWT"})


class ASCClient:
    def __init__(self, key_id: str, issuer_id: str, private_key_pem: str):
        self.key_id = key_id
        self.issuer_id = issuer_id
        self.private_key_pem = private_key_pem
        self._token = None
        self._token_ts = 0

    def _headers(self):
        if not self._token or (time.time() - self._token_ts) > 600:
            self._token = make_jwt(self.key_id, self.issuer_id, self.private_key_pem)
            self._token_ts = time.time()
        return {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
        }

    def request(self, method: str, path: str, params=None, body=None):
        url = path if path.startswith("http") else f"{API_BASE}{path}"
        resp = requests.request(method, url, headers=self._headers(), params=params, json=body, timeout=30)
        return resp


def format_errors(resp) -> str:
    try:
        data = resp.json()
        errs = data.get("errors", [])
        if errs:
            return "; ".join(f"[{e.get('code')}] {e.get('title')}: {e.get('detail')}" for e in errs)
        return json.dumps(data, ensure_ascii=False)[:400]
    except Exception:
        return resp.text[:400]


def get_app(client: ASCClient, bundle_id: str):
    r = client.request("GET", "/apps", params={"filter[bundleId]": bundle_id})
    if r.status_code != 200:
        raise RuntimeError(f"Failed to query app ({r.status_code}): {format_errors(r)}")
    apps = r.json().get("data", [])
    if not apps:
        raise RuntimeError(f"No app found with bundleId={bundle_id}")
    return apps[0]


def get_or_create_external_group(client: ASCClient, app_id: str, preferred_name: str = ""):
    r = client.request("GET", f"/apps/{app_id}/betaGroups", params={"limit": 50})
    if r.status_code != 200:
        raise RuntimeError(f"Failed to list betaGroups ({r.status_code}): {format_errors(r)}")
    groups = r.json().get("data", [])
    print(f"Found {len(groups)} TestFlight group(s):")
    external_groups = []
    for g in groups:
        attrs = g.get("attributes", {})
        is_int = attrs.get("isInternalGroup", False)
        name = attrs.get("name", "")
        pub = attrs.get("publicLink") or ""
        print(f"  - [{g['id']}] {name} | internal={is_int} | publicLinkEnabled={attrs.get('publicLinkEnabled')} | {pub}")
        if not is_int:
            external_groups.append(g)

    if preferred_name:
        for g in external_groups:
            if g.get("attributes", {}).get("name") == preferred_name:
                return g
    if external_groups:
        return external_groups[0]

    # Create a new external group if none exists
    create_name = preferred_name or "External Testers"
    r = client.request(
        "POST",
        "/betaGroups",
        body={
            "data": {
                "type": "betaGroups",
                "attributes": {"name": create_name, "publicLinkEnabled": True},
                "relationships": {"app": {"data": {"type": "apps", "id": app_id}}},
            }
        },
    )
    if r.status_code not in (200, 201):
        raise RuntimeError(f"Failed to create external betaGroup ({r.status_code}): {format_errors(r)}")
    grp = r.json()["data"]
    print(f"Created external group: {grp['attributes']['name']} ({grp['id']})")
    return grp


def find_tester_by_email(client: ASCClient, email: str):
    for candidate in (email, email.lower()):
        r = client.request("GET", "/betaTesters", params={"filter[email]": candidate, "limit": 10})
        if r.status_code == 200:
            items = r.json().get("data", [])
            if items:
                return items[0]
    return None


def ensure_testers_in_group(client: ASCClient, group_id: str, testers: list):
    for t in testers:
        email = t["email"].strip()
        first_name = t.get("firstName", "").strip()
        last_name = t.get("lastName", "").strip()
        existing = find_tester_by_email(client, email)
        if existing:
            tid = existing["id"]
            r = client.request(
                "POST",
                f"/betaGroups/{group_id}/relationships/betaTesters",
                body={"data": [{"type": "betaTesters", "id": tid}]},
            )
            if r.status_code in (200, 204):
                print(f"Added existing tester {email} ({tid}) to group {group_id}")
            else:
                print(f"Note adding existing tester {email} ({r.status_code}): {format_errors(r)}")
        else:
            attrs = {"email": email}
            if first_name:
                attrs["firstName"] = first_name
            if last_name:
                attrs["lastName"] = last_name
            r = client.request(
                "POST",
                "/betaTesters",
                body={
                    "data": {
                        "type": "betaTesters",
                        "attributes": attrs,
                        "relationships": {
                            "betaGroups": {"data": [{"type": "betaGroups", "id": group_id}]}
                        },
                    }
                },
            )
            if r.status_code in (200, 201):
                tid = r.json()["data"]["id"]
                print(f"Created & added tester {email} ({first_name} {last_name}) -> {tid}")
            elif r.status_code == 409:
                # Race or case mismatch; try looking up again
                existing = find_tester_by_email(client, email)
                if existing:
                    r2 = client.request(
                        "POST",
                        f"/betaGroups/{group_id}/relationships/betaTesters",
                        body={"data": [{"type": "betaTesters", "id": existing["id"]}]},
                    )
                    print(f"Tester {email} existed (409); attached to group -> {r2.status_code}")
                else:
                    print(f"Warning: 409 creating tester {email}: {format_errors(r)}")
            else:
                print(f"Warning: failed creating tester {email} ({r.status_code}): {format_errors(r)}")


def find_ready_build(client: ASCClient, app_id: str, build_version: str = "", wait_seconds: int = 0):
    deadline = time.time() + max(0, wait_seconds)
    while True:
        params = {
            "filter[app]": app_id,
            "sort": "-uploadedDate",
            "limit": 10,
            "include": "buildBetaDetail,preReleaseVersion",
        }
        if build_version:
            params["filter[version]"] = str(build_version)
        r = client.request("GET", "/builds", params=params)
        if r.status_code != 200:
            raise RuntimeError(f"Failed to list builds ({r.status_code}): {format_errors(r)}")
        data = r.json()
        builds = data.get("data", [])
        included = {(item["type"], item["id"]): item for item in data.get("included", [])}

        if builds:
            print("Recent builds:")
            for b in builds[:5]:
                a = b.get("attributes", {})
                bd_ref = b.get("relationships", {}).get("buildBetaDetail", {}).get("data") or {}
                bd = included.get(("buildBetaDetails", bd_ref.get("id")), {}).get("attributes", {})
                print(
                    f"  - Build {a.get('version')} ({b['id']}): processing={a.get('processingState')}, "
                    f"expired={a.get('expired')}, encryption={a.get('usesNonExemptEncryption')}, "
                    f"internalState={bd.get('internalBuildState')}, externalState={bd.get('externalBuildState')}"
                )

            # Pick first matching build
            for b in builds:
                a = b.get("attributes", {})
                if a.get("expired"):
                    continue
                state = a.get("processingState")
                if state == "VALID":
                    return b, included
                if state == "INVALID":
                    if build_version:
                        raise RuntimeError(f"Target build {build_version} is INVALID in App Store Connect.")
                    continue
                # Still PROCESSING
                if time.time() < deadline:
                    print(f"Build {a.get('version')} is still {state}; waiting 20s...")
                    time.sleep(20)
                    break
                else:
                    print(f"Build {a.get('version')} is still {state} and wait timeout reached.")
                    return None, included
            else:
                if time.time() < deadline:
                    print("Target build not visible yet; waiting 20s...")
                    time.sleep(20)
                else:
                    return None, included
        else:
            if time.time() < deadline:
                print(f"Build {build_version or '(latest)'} not listed yet; waiting 20s...")
                time.sleep(20)
            else:
                return None, {}


def ensure_build_metadata(client: ASCClient, build_obj: dict):
    build_id = build_obj["id"]
    attrs = build_obj.get("attributes", {})

    # 1. Ensure export compliance flag is set to False
    if attrs.get("usesNonExemptEncryption") is None:
        r = client.request(
            "PATCH",
            f"/builds/{build_id}",
            body={"data": {"type": "builds", "id": build_id, "attributes": {"usesNonExemptEncryption": False}}},
        )
        print(f"PATCH usesNonExemptEncryption=false -> {r.status_code} {format_errors(r) if r.status_code >= 300 else 'OK'}")

    # 2. Ensure "What to Test" localization exists
    r = client.request("GET", f"/builds/{build_id}/betaBuildLocalizations")
    existing_locs = {}
    if r.status_code == 200:
        for loc in r.json().get("data", []):
            existing_locs[loc["attributes"]["locale"]] = loc

    for locale, text in (("tr", DEFAULT_WHATS_NEW_TR), ("en-GB", DEFAULT_WHATS_NEW_EN)):
        if locale in existing_locs:
            if not (existing_locs[locale]["attributes"].get("whatsNew") or "").strip():
                lid = existing_locs[locale]["id"]
                r2 = client.request(
                    "PATCH",
                    f"/betaBuildLocalizations/{lid}",
                    body={"data": {"type": "betaBuildLocalizations", "id": lid, "attributes": {"whatsNew": text}}},
                )
                print(f"Updated whatsNew ({locale}) -> {r2.status_code}")
        else:
            r2 = client.request(
                "POST",
                "/betaBuildLocalizations",
                body={
                    "data": {
                        "type": "betaBuildLocalizations",
                        "attributes": {"locale": locale, "whatsNew": text},
                        "relationships": {"build": {"data": {"type": "builds", "id": build_id}}},
                    }
                },
            )
            print(f"Created whatsNew ({locale}) -> {r2.status_code} {format_errors(r2) if r2.status_code >= 300 else 'OK'}")


def attach_and_submit_build(client: ASCClient, group_id: str, build_obj: dict, included: dict):
    build_id = build_obj["id"]
    bver = build_obj.get("attributes", {}).get("version")

    # 1. Attach build to external beta group
    r = client.request(
        "POST",
        f"/betaGroups/{group_id}/relationships/builds",
        body={"data": [{"type": "builds", "id": build_id}]},
    )
    if r.status_code in (200, 204):
        print(f"Attached Build {bver} ({build_id}) to external group {group_id}")
    else:
        print(f"Attach Build {bver} to group -> {r.status_code}: {format_errors(r)}")

    # 2. Check external beta state & submit for Beta App Review if needed
    bd_ref = build_obj.get("relationships", {}).get("buildBetaDetail", {}).get("data") or {}
    bd = included.get(("buildBetaDetails", bd_ref.get("id")), {}).get("attributes", {})
    ext_state = bd.get("externalBuildState", "")
    print(f"Build {bver} externalBuildState={ext_state}")

    if ext_state in ("READY_FOR_BETA_TESTING", "IN_BETA_TESTING", "WAITING_FOR_BETA_REVIEW", "IN_BETA_REVIEW"):
        print(f"Build {bver} already in state {ext_state}; no new Beta Review submission needed.")
        return

    r = client.request(
        "POST",
        "/betaAppReviewSubmissions",
        body={
            "data": {
                "type": "betaAppReviewSubmissions",
                "relationships": {"build": {"data": {"type": "builds", "id": build_id}}},
            }
        },
    )
    if r.status_code in (200, 201):
        sub_state = r.json().get("data", {}).get("attributes", {}).get("betaReviewState")
        print(f"Submitted Build {bver} for Beta App Review -> state={sub_state}")
    else:
        print(f"Beta App Review submission returned {r.status_code}: {format_errors(r)}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle-id", default=os.environ.get("ASC_BUNDLE_ID", DEFAULT_BUNDLE_ID))
    parser.add_argument("--group-name", default=os.environ.get("TESTFLIGHT_GROUP_NAME", ""))
    parser.add_argument("--build-version", default=os.environ.get("TARGET_BUILD_VERSION", ""))
    parser.add_argument("--wait-seconds", type=int, default=int(os.environ.get("ASC_WAIT_SECONDS", "0")))
    parser.add_argument("--extra-testers-json", default=os.environ.get("EXTRA_TESTERS_JSON", ""))
    args = parser.parse_args()

    key_id = os.environ["ASC_API_KEY_ID"].strip()
    issuer_id = os.environ["ASC_API_ISSUER_ID"].strip()
    p8_b64 = os.environ["ASC_API_KEY_P8_BASE64"].strip().replace("\r", "").replace("\n", "").replace(" ", "")
    private_key_pem = base64.b64decode(p8_b64).decode("utf-8")

    testers = list(DEFAULT_TESTERS)
    if args.extra_testers_json.strip():
        testers.extend(json.loads(args.extra_testers_json))

    client = ASCClient(key_id, issuer_id, private_key_pem)
    app = get_app(client, args.bundle_id)
    app_id = app["id"]
    print(f"App: {app['attributes'].get('name')} ({app['attributes'].get('bundleId')}, id={app_id})")

    group = get_or_create_external_group(client, app_id, args.group_name)
    group_id = group["id"]
    print(f"Using external group: {group['attributes'].get('name')} ({group_id})")

    ensure_testers_in_group(client, group_id, testers)

    build_obj, included = find_ready_build(client, app_id, args.build_version, args.wait_seconds)
    if not build_obj:
        print("No VALID build ready yet to attach.")
        return

    ensure_build_metadata(client, build_obj)
    attach_and_submit_build(client, group_id, build_obj, included)

    # Also list current testers in this external group for confirmation
    r = client.request("GET", f"/betaGroups/{group_id}/betaTesters", params={"limit": 50})
    if r.status_code == 200:
        members = r.json().get("data", [])
        print(f"External group now has {len(members)} tester(s):")
        for m in members:
            a = m.get("attributes", {})
            print(f"  - {a.get('firstName', '')} {a.get('lastName', '')} <{a.get('email')}> | state={a.get('state')}")


if __name__ == "__main__":
    main()
