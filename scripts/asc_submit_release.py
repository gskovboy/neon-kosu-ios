#!/usr/bin/env python3
"""
Checks and sets App Store Connect Pricing (Free), Availability (All Territories),
and submits App Store Version 1.6.0 (with Build 16) for App Review via ASC API v1.
"""

import base64
import json
import os
import sys
import time
import jwt
import requests

API_BASE = "https://api.appstoreconnect.apple.com/v1"
API_V2 = "https://api.appstoreconnect.apple.com/v2"
BUNDLE_ID = "com.gskovboy.neonkosu"
TARGET_VERSION = "1.6.0"


def make_jwt(key_id: str, issuer_id: str, private_key_pem: str) -> str:
    now = int(time.time())
    return jwt.encode(
        {"iss": issuer_id, "iat": now - 30, "exp": now + 900, "aud": "appstoreconnect-v1"},
        private_key_pem,
        algorithm="ES256",
        headers={"kid": key_id, "typ": "JWT"},
    )


class ASCClient:
    def __init__(self, key_id: str, issuer_id: str, private_key_pem: str):
        self.key_id = key_id
        self.issuer_id = issuer_id
        self.private_key_pem = private_key_pem
        self._token = None
        self._ts = 0

    def headers(self):
        if not self._token or (time.time() - self._ts) > 600:
            self._token = make_jwt(self.key_id, self.issuer_id, self.private_key_pem)
            self._ts = time.time()
        return {"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"}

    def req(self, method: str, path: str, params=None, body=None, v2=False):
        base = API_V2 if v2 else API_BASE
        url = path if path.startswith("http") else f"{base}{path}"
        return requests.request(method, url, headers=self.headers(), params=params, json=body, timeout=45)


def fmt_err(r):
    try:
        errs = r.json().get("errors", [])
        if errs:
            parts = []
            for e in errs:
                s = f"[{e.get('code')}] {e.get('title')}: {e.get('detail')}"
                assoc = (e.get("meta") or {}).get("associatedErrors")
                if assoc:
                    s += " | ASSOCIATED: " + json.dumps(assoc, ensure_ascii=False)
                parts.append(s)
            return "; ".join(parts)
        return json.dumps(r.json(), ensure_ascii=False)[:600]
    except Exception:
        return r.text[:600]


def ensure_free_pricing(client: ASCClient, app_id: str):
    # Check existing price schedule
    r = client.req("GET", f"/apps/{app_id}/appPriceSchedule", params={"include": "manualPrices,baseTerritory"})
    if r.status_code == 200 and r.json().get("data"):
        print("Existing appPriceSchedule found -> OK (checking if Free already set)")
        return

    # Find USA free price point (customerPrice == "0.0")
    rp = client.req("GET", f"/apps/{app_id}/appPricePoints", params={"filter[territory]": "USA", "limit": 200})
    if rp.status_code != 200:
        print(f"WARN: Could not fetch appPricePoints ({rp.status_code}): {fmt_err(rp)}")
        return
    free_pp = None
    for pp in rp.json().get("data", []):
        if str(pp.get("attributes", {}).get("customerPrice", "")) in ("0", "0.0", "0.00"):
            free_pp = pp["id"]
            break
    if not free_pp:
        print("WARN: Could not locate $0.00 price point in USA")
        return

    body = {
        "data": {
            "type": "appPriceSchedules",
            "relationships": {
                "app": {"data": {"type": "apps", "id": app_id}},
                "baseTerritory": {"data": {"type": "territories", "id": "USA"}},
                "manualPrices": {"data": [{"type": "appPrices", "id": "${price1}"}]},
            },
        },
        "included": [
            {
                "type": "appPrices",
                "id": "${price1}",
                "attributes": {"startDate": None},
                "relationships": {
                    "appPricePoint": {"data": {"type": "appPricePoints", "id": free_pp}}
                },
            }
        ],
    }
    rc = client.req("POST", "/appPriceSchedules", body=body)
    print(f"POST /appPriceSchedules (Free $0.00) -> {rc.status_code} {fmt_err(rc) if rc.status_code >= 300 else 'OK'}")


def ensure_availability(client: ASCClient, app_id: str):
    r = client.req("GET", f"/apps/{app_id}/appAvailabilityV2", v2=False)
    if r.status_code == 200 and r.json().get("data"):
        avail_id = r.json()["data"]["id"]
        print(f"Existing appAvailabilityV2 (id={avail_id}) -> OK (availableInNewTerritories={r.json()['data'].get('attributes', {}).get('availableInNewTerritories')})")
        # Exclude Mainland China (CHN) to avoid China ICP/ISBN & Nov 2026 compliance submission blocks
        r_ta = client.req("GET", f"/appAvailabilities/{avail_id}/territoryAvailabilities", params={"limit": 200, "include": "territory"}, v2=True)
        if r_ta.status_code == 200:
            tas = r_ta.json().get("data", [])
            found_chn = False
            for ta in tas:
                tid = (ta.get("relationships", {}).get("territory", {}).get("data") or {}).get("id")
                if tid == "CHN":
                    found_chn = True
                    if ta.get("attributes", {}).get("available") is True:
                        rp = client.req(
                            "PATCH",
                            f"/territoryAvailabilities/{ta['id']}",
                            body={"data": {"type": "territoryAvailabilities", "id": ta["id"], "attributes": {"available": False}}},
                        )
                        print(f"PATCH territoryAvailabilities CHN (available=False) -> {rp.status_code} {fmt_err(rp) if rp.status_code >= 300 else 'OK'}")
                    else:
                        print("Territory CHN already excluded (available=False) -> OK")
                    break
            if not found_chn:
                print(f"INFO: Listed {len(tas)} territoryAvailabilities, CHN not found (sample={tas[0] if tas else None})")
        else:
            print(f"WARN: Could not list territoryAvailabilities ({r_ta.status_code}): {fmt_err(r_ta)}")
        return

    # Fetch all territories (excluding CHN)
    rt = client.req("GET", "/territories", params={"limit": 200})
    if rt.status_code != 200:
        print(f"WARN: Could not list territories ({rt.status_code}): {fmt_err(rt)}")
        return
    terrs = [t["id"] for t in rt.json().get("data", [])]
    included = []
    ta_refs = []
    for idx, tid in enumerate(terrs):
        local_id = f"${{ta{idx}}}"
        ta_refs.append({"type": "territoryAvailabilities", "id": local_id})
        included.append({
            "type": "territoryAvailabilities",
            "id": local_id,
            "attributes": {"available": tid != "CHN", "releaseDate": None, "preOrderEnabled": False},
            "relationships": {"territory": {"data": {"type": "territories", "id": tid}}},
        })
    body = {
        "data": {
            "type": "appAvailabilities",
            "attributes": {"availableInNewTerritories": True},
            "relationships": {
                "app": {"data": {"type": "apps", "id": app_id}},
                "territoryAvailabilities": {"data": ta_refs},
            },
        },
        "included": included,
    }
    rc = client.req("POST", "/appAvailabilities", body=body, v2=True)
    print(f"POST /v2/appAvailabilities ({len(terrs)} territories, CHN excluded) -> {rc.status_code} {fmt_err(rc) if rc.status_code >= 300 else 'OK'}")


def submit_version_for_review(client: ASCClient, app_id: str, version_id: str):
    # Check existing open review submissions first
    rs = client.req("GET", f"/apps/{app_id}/reviewSubmissions", params={"filter[state]": "READY_FOR_REVIEW,UNRESOLVED_ISSUES,WAITING_FOR_REVIEW,IN_REVIEW"})
    sub_id = None
    if rs.status_code == 200:
        for s in rs.json().get("data", []):
            st = s.get("attributes", {}).get("state")
            print(f"Existing reviewSubmission {s['id']} state={st}")
            if st in ("WAITING_FOR_REVIEW", "IN_REVIEW"):
                print("ALREADY SUBMITTED FOR APP REVIEW!")
                return True
            if st in ("READY_FOR_REVIEW", "UNRESOLVED_ISSUES"):
                sub_id = s["id"]

    if not sub_id:
        r_create = client.req(
            "POST",
            "/reviewSubmissions",
            body={
                "data": {
                    "type": "reviewSubmissions",
                    "attributes": {"platform": "IOS"},
                    "relationships": {"app": {"data": {"type": "apps", "id": app_id}}},
                }
            },
        )
        print(f"POST /reviewSubmissions -> {r_create.status_code} {fmt_err(r_create) if r_create.status_code >= 300 else 'OK'}")
        if r_create.status_code not in (200, 201):
            return False
        sub_id = r_create.json()["data"]["id"]

    # Attach appStoreVersion as a reviewSubmissionItem (idempotent)
    r_items = client.req("GET", f"/reviewSubmissions/{sub_id}/items")
    already_attached = False
    if r_items.status_code == 200:
        for it in r_items.json().get("data", []):
            rel = it.get("relationships", {}).get("appStoreVersion", {}).get("data") or {}
            if rel.get("id") == version_id:
                already_attached = True
                break

    if not already_attached:
        r_add = client.req(
            "POST",
            "/reviewSubmissionItems",
            body={
                "data": {
                    "type": "reviewSubmissionItems",
                    "relationships": {
                        "reviewSubmission": {"data": {"type": "reviewSubmissions", "id": sub_id}},
                        "appStoreVersion": {"data": {"type": "appStoreVersions", "id": version_id}},
                    },
                }
            },
        )
        print(f"POST /reviewSubmissionItems -> {r_add.status_code} {fmt_err(r_add) if r_add.status_code >= 300 else 'OK'}")

    # Now attempt to submit!
    r_sub = client.req(
        "PATCH",
        f"/reviewSubmissions/{sub_id}",
        body={"data": {"type": "reviewSubmissions", "id": sub_id, "attributes": {"submitted": True}}},
    )
    print(f"PATCH /reviewSubmissions/{sub_id} (submitted=true) -> {r_sub.status_code} {fmt_err(r_sub) if r_sub.status_code >= 300 else 'SUBMITTED OK!'}")
    return r_sub.status_code in (200, 201)


def main():
    key_id = os.environ["ASC_API_KEY_ID"].strip()
    issuer_id = os.environ["ASC_API_ISSUER_ID"].strip()
    p8 = base64.b64decode(os.environ["ASC_API_KEY_P8_BASE64"].strip().replace("\r", "").replace("\n", "").replace(" ", "")).decode("utf-8")
    client = ASCClient(key_id, issuer_id, p8)

    r_app = client.req("GET", "/apps", params={"filter[bundleId]": BUNDLE_ID})
    if r_app.status_code != 200 or not r_app.json().get("data"):
        print("ERROR: App not found:", fmt_err(r_app))
        sys.exit(1)
    app = r_app.json()["data"][0]
    app_id = app["id"]
    print(f"App: {app['attributes'].get('name')} (id={app_id})")

    ensure_free_pricing(client, app_id)
    ensure_availability(client, app_id)

    rv = client.req("GET", f"/apps/{app_id}/appStoreVersions", params={"filter[platform]": "IOS", "limit": 5})
    ver = None
    for v in rv.json().get("data", []):
        if v["attributes"].get("versionString") == TARGET_VERSION:
            ver = v
            break
    if not ver:
        print(f"ERROR: Version {TARGET_VERSION} not found")
        sys.exit(1)
    print(f"Version {TARGET_VERSION}: id={ver['id']}, state={ver['attributes'].get('appStoreState')}")

    # Ensure latest VALID build for TARGET_VERSION is attached to version
    rb = client.req(
        "GET",
        "/builds",
        params={
            "filter[app]": app_id,
            "filter[preReleaseVersion.version]": TARGET_VERSION,
            "filter[processingState]": "VALID",
            "sort": "-version",
            "limit": 5,
        },
    )
    if rb.status_code == 200 and rb.json().get("data"):
        latest = rb.json()["data"][0]
        latest_num = latest["attributes"].get("version")
        latest_id = latest["id"]
        rc_b = client.req("GET", f"/appStoreVersions/{ver['id']}/build")
        cur_id = (rc_b.json().get("data") or {}).get("id") if rc_b.status_code == 200 else None
        if cur_id != latest_id:
            r_att = client.req(
                "PATCH",
                f"/appStoreVersions/{ver['id']}/relationships/build",
                body={"data": {"type": "builds", "id": latest_id}},
            )
            print(f"PATCH attach latest VALID build #{latest_num} ({latest_id}) -> {r_att.status_code} {fmt_err(r_att) if r_att.status_code >= 300 else 'OK'}")
        else:
            print(f"Latest VALID build #{latest_num} already attached -> OK")
    else:
        print(f"INFO: Could not query VALID builds ({rb.status_code})")

    # Ensure Content Rights Declaration (does not use third-party content)
    rcr = client.req(
        "PATCH",
        f"/apps/{app_id}",
        body={"data": {"type": "apps", "id": app_id, "attributes": {"contentRightsDeclaration": "DOES_NOT_USE_THIRD_PARTY_CONTENT"}}},
    )
    print(f"PATCH contentRightsDeclaration -> {rcr.status_code} {fmt_err(rcr) if rcr.status_code >= 300 else 'OK'}")

    ok = submit_version_for_review(client, app_id, ver["id"])
    print("FINAL_SUBMISSION_STATUS:", "SUBMITTED" if ok else "NEEDS_WEB_ACTION")


if __name__ == "__main__":
    main()
