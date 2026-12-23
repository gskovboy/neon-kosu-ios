#!/usr/bin/env python3
"""
Syncs full bilingual (Turkish + English) metadata, categories, age rating,
TestFlight beta details, and localized App Store screenshots (1206x2622 & 1320x2868)
directly to App Store Connect via the official App Store Connect API v1.
"""

import base64
import hashlib
import json
import os
import time
from pathlib import Path
import jwt
import requests

API_BASE = "https://api.appstoreconnect.apple.com/v1"
BUNDLE_ID = os.environ.get("ASC_BUNDLE_ID", "com.gskovboy.neonkosu")
TARGET_VERSION = "1.6.0"
SUPPORT_EMAIL = "gskovboy@hotmail.com"
PRIVACY_URL = "https://gskovboy.github.io/neon-kosu-ios/privacy.html"
SUPPORT_URL = "https://gskovboy.github.io/neon-kosu-ios/privacy.html#support"
MARKETING_URL = "https://github.com/gskovboy/neon-kosu-ios"
COPYRIGHT = "2026 Nihat Apaydın"

TR_INFO = {
    "name": "Neon Koşu: Siber Yarış",
    "subtitle": "30 Sektör, Boss ve Sonsuz Hız",
    "privacyPolicyUrl": PRIVACY_URL,
}

EN_INFO = {
    "name": "Neon Run: Cyber Dash",
    "subtitle": "30 Sectors, Bosses & Speed",
    "privacyPolicyUrl": PRIVACY_URL,
}

TR_VERSION_LOC = {
    "promotionalText": (
        "30 neon sektörde yarış, Mega Drone Boss'ları alt et, Overdrive ateş modunu aç "
        "ve Hoverboard ile reflekslerini test ederek en yüksek skora ulaş!"
    ),
    "description": (
        "Neon Koşu: Siber Yarış, tek elle akıcı şekilde oynayabileceğin hızlı tempolu "
        "bir 3D siberpunk koşu ve aksiyon oyunudur.\n\n"
        "NEON PİSTTE REFLEKSLERİNİ KONUŞTUR\n"
        "Sola veya sağa kaydırarak şerit değiştir, yukarı kaydırarak lazer engellerden zıpla, "
        "aşağı kaydırarak bariyerlerin altından kay ve ekrana çift dokunarak koruyucu Hoverboard'unu aktif et!\n\n"
        "OYUN ÖZELLİKLERİ\n"
        "• 30 Sektörlük Sefer Modu: 5 farklı zorluk seviyesi, rengârenk neon biyomlar, "
        "yıldız hedefleri ve 6 zorlu Mega Drone Boss savaşı.\n"
        "• Sonsuz Mod: Normal (1x), Zor (1.5x) ve Kabus (2x) hız seçenekleriyle kendi rekorunu kır "
        "ve liderlik tablosunda yüksel.\n"
        "• Overdrive ve Turbo Pedler: Kıl payı geçişlerle kombo yap, altın ve nadir elmasları topla, "
        "rampalardan uç ve Overdrive modunda engelleri parçala.\n"
        "• Güçlendirmeler ve Neon Kostümler: Mıknatıs, Kalkan, Skor Çarpanı ve Nitro Başlangıç "
        "güçlerini yükselt; Siber Koşucu, Neon Hayalet, Altın Drone ve Plazma Zırh kostümlerini aç.\n"
        "• Günlük Ödüller ve Şans Çarkı: Günlük görevleri tamamla, giriş serisi ödüllerini al "
        "ve şans çarkını çevirerek ekstra ödüller kazan.\n"
        "• Türkçe ve İngilizce Dil Desteği: Üyelik veya giriş gerektirmez; uygulamayı aç ve hemen koşmaya başla."
    ),
    "keywords": "koşu,oyunu,neon,sonsuz,yarış,arcade,refleks,lazer,boss,siber,hız,aksiyon,hoverboard,macera,puan",
    "supportUrl": SUPPORT_URL,
    "marketingUrl": MARKETING_URL,
}

EN_VERSION_LOC = {
    "promotionalText": (
        "Race through 30 neon cyberpunk sectors, battle mega drone bosses, trigger Overdrive mode, "
        "and ride hoverboards to beat your high score!"
    ),
    "description": (
        "Neon Run: Cyber Dash is a fast-paced 3D cyberpunk endless runner and campaign arcade game "
        "built for crisp, responsive one-hand play.\n\n"
        "DASH THROUGH THE NEON HIGHWAY\n"
        "Swipe left or right to switch lanes, swipe up to leap over laser barriers, swipe down "
        "to slide under overhead gates, and double-tap anytime to deploy your protective hoverboard.\n\n"
        "GAME FEATURES\n"
        "• 30 Campaign Sectors: Progress across 5 difficulty tiers with unique neon biomes, "
        "star ratings, and 6 intense Mega Drone Boss fights.\n"
        "• Endless Mode: Test your reflexes in Normal (1x), Hard (1.5x), and Nightmare (2x) "
        "speed modes to climb the leaderboard.\n"
        "• Overdrive & Turbo Pads: Chain near-misses, collect coins and rare gems, launch off "
        "neon ramps, and smash through obstacles at blazing speed.\n"
        "• Upgrades & Neon Skins: Power up your Magnet, Shield, Score Multiplier, and Nitro Headstart, "
        "and unlock glowing cyber runner skins.\n"
        "• Daily Rewards & Spin Wheel: Complete daily missions, claim streak bonuses, "
        "and spin the wheel for extra rewards.\n"
        "• English & Turkish Support: No account or sign-in required—jump straight into the action anywhere."
    ),
    "keywords": "endless,runner,neon,cyber,arcade,dash,reflex,laser,boss,speed,action,hoverboard,synthwave,retro",
    "supportUrl": SUPPORT_URL,
    "marketingUrl": MARKETING_URL,
}

TR_BETA_LOC = {
    "description": (
        "Neon Koşu: Siber Yarış, 30 sektörlü sefer modu, Mega Drone Boss savaşları, Sonsuz Mod, "
        "Hoverboard ve Overdrive mekanikleri sunan 3D neon koşu oyunudur. Türkçe ve İngilizce dil "
        "desteği içerir. Lütfen tam ekran görünümü, dokunmatik kaydırma kontrollerini, menü düzenini ve performansı test edin."
    ),
    "feedbackEmail": SUPPORT_EMAIL,
    "marketingUrl": MARKETING_URL,
    "privacyPolicyUrl": PRIVACY_URL,
}

EN_BETA_LOC = {
    "description": (
        "Neon Run: Cyber Dash (Neon Koşu: Siber Yarış) is a fast-paced 3D neon endless runner and "
        "30-sector campaign arcade game with English and Turkish language support. Swipe to switch lanes, "
        "jump over barriers, slide under gates, activate hoverboards, and battle cyber bosses."
    ),
    "feedbackEmail": SUPPORT_EMAIL,
    "marketingUrl": MARKETING_URL,
    "privacyPolicyUrl": PRIVACY_URL,
}

REVIEW_NOTES = (
    "App Review Information (Guideline 2.1 — Neon Run: Cyber Dash / Neon Koşu: Siber Yarış v1.6.0):\n\n"
    "1. Screen Recording: A physical-device screen recording demonstrating launch, gameplay, campaign, shop, and settings is attached in our App Store Connect reply.\n\n"
    "2. Purpose & Target Audience: Neon Run: Cyber Dash is a casual, single-player 3D cyberpunk endless runner and 30-sector campaign arcade game for general audiences (ages 4+). It provides quick, offline-capable one-hand reflex entertainment with 30 campaign stages, Mega Drone boss fights, an Endless mode, unlockable runner skins, hoverboards, running trails, and power-up upgrades.\n\n"
    "3. Setup & Accessing Main Features: No account creation, login, or sample files are required. Launch the app and tap 'Campaign' (30 sectors) or 'Endless' to play immediately. Controls: swipe left/right to switch lanes, swipe up to jump, swipe down to slide, and double-tap to deploy a hoverboard. Access upgrades, skins, hoverboards, trails, and coin-to-gem exchange via the 'Shop' button; claim daily rewards via 'Daily' / 'Wheel'; switch between English and Turkish anytime in Settings.\n\n"
    "4. External Services / Tools / Platforms: None. The app runs 100% locally on-device using Capacitor (WebView) + HTML5 Canvas + Web Audio API. No backend servers, no analytics, no ad networks, no authentication providers, no payment processors, and no AI services are used. All progress is stored locally in on-device storage.\n\n"
    "5. Regional Differences: None. The app functions identically across all available regions. It automatically displays English or Turkish based on device language (switchable in-app).\n\n"
    "6. Regulated Industry / Third-Party Material: Not applicable. All game code, procedural 3D graphics, and synthesized Web Audio sound effects/music are 100% original and self-contained.\n\n"
    "7. In-App Purchases: None implemented in v1.6.0. The app is 100% free with no ads, no IAPs, and no user tracking; all items are unlocked solely with in-game coins and gems earned through gameplay."
)


def make_jwt(key_id: str, issuer_id: str, private_key_pem: str) -> str:
    now = int(time.time())
    payload = {"iss": issuer_id, "iat": now - 30, "exp": now + 900, "aud": "appstoreconnect-v1"}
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
        return {"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"}

    def req(self, method: str, path: str, params=None, body=None):
        url = path if path.startswith("http") else f"{API_BASE}{path}"
        return requests.request(method, url, headers=self._headers(), params=params, json=body, timeout=45)


def fmt_err(resp) -> str:
    try:
        errs = resp.json().get("errors", [])
        if errs:
            return "; ".join(f"[{e.get('code')}] {e.get('title')}: {e.get('detail')}" for e in errs)
        return resp.text[:350]
    except Exception:
        return resp.text[:350]


def upload_screenshots_for_loc(client: ASCClient, loc_id: str, locale: str, display_type: str, folder: Path):
    pngs = sorted(folder.glob("*.png"))
    if not pngs:
        print(f"  [skip] No PNGs in {folder}")
        return

    # Find or create screenshot set
    r = client.req("GET", f"/appStoreVersionLocalizations/{loc_id}/appScreenshotSets", params={"limit": 50})
    set_id = None
    if r.status_code == 200:
        for s in r.json().get("data", []):
            if s.get("attributes", {}).get("screenshotDisplayType") == display_type:
                set_id = s["id"]
                break

    if not set_id:
        r = client.req(
            "POST",
            "/appScreenshotSets",
            body={
                "data": {
                    "type": "appScreenshotSets",
                    "attributes": {"screenshotDisplayType": display_type},
                    "relationships": {
                        "appStoreVersionLocalization": {
                            "data": {"type": "appStoreVersionLocalizations", "id": loc_id}
                        }
                    },
                }
            },
        )
        if r.status_code not in (200, 201):
            print(f"  [warn] Create screenshotSet {display_type} ({locale}) -> {r.status_code}: {fmt_err(r)}")
            return
        set_id = r.json()["data"]["id"]
        print(f"  Created screenshotSet {display_type} ({locale}) -> {set_id}")

    # Check existing screenshots
    r = client.req("GET", f"/appScreenshotSets/{set_id}/appScreenshots", params={"limit": 50})
    existing = r.json().get("data", []) if r.status_code == 200 else []
    existing_names = {
        x.get("attributes", {}).get("fileName"): x
        for x in existing
        if x.get("attributes", {}).get("assetDeliveryState", {}).get("state") in ("COMPLETE", "AWAITING_UPLOAD", "UPLOAD_COMPLETE")
    }

    target_names = [p.name for p in pngs]
    if existing and sorted(existing_names.keys()) == sorted(target_names):
        print(f"  [ok] {locale} {display_type} already has all {len(pngs)} matching screenshots.")
        return

    # Delete stale/failed screenshots in this set so order & language are clean
    for x in existing:
        xid = x["id"]
        client.req("DELETE", f"/appScreenshots/{xid}")

    for p in pngs:
        raw = p.read_bytes()
        md5_hex = hashlib.md5(raw).hexdigest()
        r1 = client.req(
            "POST",
            "/appScreenshots",
            body={
                "data": {
                    "type": "appScreenshots",
                    "attributes": {"fileSize": len(raw), "fileName": p.name},
                    "relationships": {
                        "appScreenshotSet": {"data": {"type": "appScreenshotSets", "id": set_id}}
                    },
                }
            },
        )
        if r1.status_code not in (200, 201):
            print(f"  [warn] Reserve screenshot {p.name} ({locale}/{display_type}) -> {r1.status_code}: {fmt_err(r1)}")
            continue
        ss = r1.json()["data"]
        ss_id = ss["id"]
        ops = ss.get("attributes", {}).get("uploadOperations", [])
        upload_ok = True
        for op in ops:
            offset = op["offset"]
            length = op["length"]
            hdrs = {h["name"]: h["value"] for h in op.get("requestHeaders", [])}
            ur = requests.request(op["method"], op["url"], headers=hdrs, data=raw[offset : offset + length], timeout=60)
            if ur.status_code not in (200, 201, 204):
                print(f"  [warn] Upload chunk failed for {p.name}: {ur.status_code}")
                upload_ok = False
                break
        if not upload_ok:
            continue
        r3 = client.req(
            "PATCH",
            f"/appScreenshots/{ss_id}",
            body={
                "data": {
                    "type": "appScreenshots",
                    "id": ss_id,
                    "attributes": {"uploaded": True, "sourceFileChecksum": md5_hex},
                }
            },
        )
        if r3.status_code == 200:
            print(f"  Uploaded {locale}/{display_type}/{p.name} OK")
        else:
            print(f"  [warn] Commit {p.name} -> {r3.status_code}: {fmt_err(r3)}")


def sync_app_info(client: ASCClient, app_id: str):
    r = client.req("GET", f"/apps/{app_id}/appInfos", params={"limit": 10})
    if r.status_code != 200:
        print(f"[warn] GET appInfos -> {r.status_code}: {fmt_err(r)}")
        return None
    infos = r.json().get("data", [])
    if not infos:
        print("[warn] No appInfos found")
        return None
    # Pick editable appInfo
    editable_states = {"PREPARE_FOR_SUBMISSION", "DEVELOPER_REJECTED", "REJECTED", "METADATA_REJECTED", "WAITING_FOR_REVIEW"}
    app_info = next((i for i in infos if i.get("attributes", {}).get("appStoreState") in editable_states), infos[0])
    info_id = app_info["id"]
    print(f"AppInfo: {info_id} (state={app_info.get('attributes', {}).get('appStoreState')})")

    # 1. Categories: Dynamically verify exact GAMES / Action / Casual IDs from Apple
    cat_r = client.req("GET", "/appCategories", params={"filter[platforms]": "IOS", "include": "subcategories", "limit": 200})
    games_id, action_id, sub2_id = "GAMES", "GAMES_ACTION", "GAMES_CASUAL"
    if cat_r.status_code == 200:
        cat_json = cat_r.json()
        for c in cat_json.get("data", []):
            if c["id"] == "GAMES":
                games_id = c["id"]
                subs = [s["id"] for s in c.get("relationships", {}).get("subcategories", {}).get("data", [])]
                action_id = next((s for s in subs if "ACTION" in s), action_id)
                sub2_id = next((s for s in subs if "CASUAL" in s or "RACING" in s or "ADVENTURE" in s), sub2_id)
                break
    rc = client.req(
        "PATCH",
        f"/appInfos/{info_id}",
        body={
            "data": {
                "type": "appInfos",
                "id": info_id,
                "relationships": {
                    "primaryCategory": {"data": {"type": "appCategories", "id": games_id}},
                    "primarySubcategoryOne": {"data": {"type": "appCategories", "id": action_id}},
                    "primarySubcategoryTwo": {"data": {"type": "appCategories", "id": sub2_id}},
                },
            }
        },
    )
    print(f"Set Categories ({games_id} > {action_id}, {sub2_id}) -> {rc.status_code} {fmt_err(rc) if rc.status_code >= 300 else 'OK'}")

    # 2. AppInfo localizations (TR + existing EN / en-US / en-GB)
    rl = client.req("GET", f"/appInfos/{info_id}/appInfoLocalizations", params={"limit": 50})
    existing_locs = {x["attributes"]["locale"]: x for x in (rl.json().get("data", []) if rl.status_code == 200 else [])}
    print(f"Existing appInfoLocalizations: {list(existing_locs.keys())}")

    desired_locales = {"tr": TR_INFO, "en-US": EN_INFO}
    if "en-GB" in existing_locs:
        desired_locales["en-GB"] = EN_INFO

    for locale, attrs in desired_locales.items():
        if locale in existing_locs:
            lid = existing_locs[locale]["id"]
            rp = client.req(
                "PATCH",
                f"/appInfoLocalizations/{lid}",
                body={"data": {"type": "appInfoLocalizations", "id": lid, "attributes": attrs}},
            )
            print(f"PATCH appInfoLocalization ({locale}) -> {rp.status_code} {fmt_err(rp) if rp.status_code >= 300 else 'OK'}")
        else:
            rp = client.req(
                "POST",
                "/appInfoLocalizations",
                body={
                    "data": {
                        "type": "appInfoLocalizations",
                        "attributes": {"locale": locale, **attrs},
                        "relationships": {"appInfo": {"data": {"type": "appInfos", "id": info_id}}},
                    }
                },
            )
            print(f"POST appInfoLocalization ({locale}) -> {rp.status_code} {fmt_err(rp) if rp.status_code >= 300 else 'OK'}")

    # 3. Age Rating Declaration (4+)
    ra = client.req("GET", f"/appInfos/{info_id}/ageRatingDeclaration")
    if ra.status_code == 200:
        ar = ra.json()["data"]
        ar_id = ar["id"]
        cur_attrs = ar.get("attributes", {})
        print(f"Current ageRatingDeclaration ({ar_id}): {json.dumps(cur_attrs)}")
        patch_attrs = {}
        none_fields = {
            "alcoholTobaccoOrDrugUseOrReferences",
            "contests",
            "gamblingSimulated",
            "horrorOrFearThemes",
            "matureOrSuggestiveThemes",
            "medicalOrTreatmentInformation",
            "profanityOrCrudeHumor",
            "sexualContentGraphicAndNudity",
            "sexualContentOrNudity",
            "violenceCartoonOrFantasy",
            "violenceRealistic",
            "violenceRealisticProlongedGraphicOrSadistic",
            "gunsOrOtherWeapons",
        }
        false_fields = {
            "gambling",
            "unrestrictedWebAccess",
            "lootBox",
            "messagingAndChat",
            "userGeneratedContent",
            "healthOrWellnessTopics",
            "parentalControls",
            "ageAssurance",
            "advertising",
            "socialMedia",
            "sharedLocation",
            "socialMediaAgeRestricted",
            "datingAndRelationships",
        }
        for k in cur_attrs:
            if k in none_fields:
                patch_attrs[k] = "NONE"
            elif k in false_fields:
                patch_attrs[k] = False
        if patch_attrs:
            rp = client.req(
                "PATCH",
                f"/ageRatingDeclarations/{ar_id}",
                body={"data": {"type": "ageRatingDeclarations", "id": ar_id, "attributes": patch_attrs}},
            )
            print(f"PATCH ageRatingDeclaration (4+) -> {rp.status_code} {fmt_err(rp) if rp.status_code >= 300 else 'OK'}")
    return list(desired_locales.keys())


def sync_app_store_version(client: ASCClient, app_id: str, target_locales: list):
    r = client.req("GET", f"/apps/{app_id}/appStoreVersions", params={"filter[platform]": "IOS", "limit": 10})
    if r.status_code != 200:
        print(f"[warn] GET appStoreVersions -> {r.status_code}: {fmt_err(r)}")
        return
    versions = r.json().get("data", [])
    if not versions:
        print("[warn] No iOS appStoreVersions found")
        return
    editable_states = {"PREPARE_FOR_SUBMISSION", "DEVELOPER_REJECTED", "REJECTED", "METADATA_REJECTED"}
    ver = next((v for v in versions if v.get("attributes", {}).get("appStoreState") in editable_states), versions[0])
    ver_id = ver["id"]
    print(f"AppStoreVersion: {ver_id} (version={ver['attributes'].get('versionString')}, state={ver['attributes'].get('appStoreState')})")

    # 1. Update versionString to 1.6.0 & copyright
    rv = client.req(
        "PATCH",
        f"/appStoreVersions/{ver_id}",
        body={
            "data": {
                "type": "appStoreVersions",
                "id": ver_id,
                "attributes": {
                    "versionString": TARGET_VERSION,
                    "copyright": COPYRIGHT,
                    "releaseType": "AFTER_APPROVAL",
                },
            }
        },
    )
    print(f"PATCH appStoreVersion (1.6.0, copyright) -> {rv.status_code} {fmt_err(rv) if rv.status_code >= 300 else 'OK'}")

    # 2. Attach latest VALID build to App Store Version
    rb = client.req("GET", "/builds", params={"filter[app]": app_id, "filter[processingState]": "VALID", "sort": "-uploadedDate", "limit": 5})
    if rb.status_code == 200:
        valid_builds = [b for b in rb.json().get("data", []) if not b.get("attributes", {}).get("expired")]
        if valid_builds:
            latest_b = valid_builds[0]
            rb_patch = client.req(
                "PATCH",
                f"/appStoreVersions/{ver_id}/relationships/build",
                body={"data": {"type": "builds", "id": latest_b["id"]}},
            )
            print(f"Attach Build {latest_b['attributes'].get('version')} to AppStoreVersion -> {rb_patch.status_code} {fmt_err(rb_patch) if rb_patch.status_code >= 300 else 'OK'}")

    # 3. Sync appStoreVersionLocalizations + screenshots
    rl = client.req("GET", f"/appStoreVersions/{ver_id}/appStoreVersionLocalizations", params={"limit": 50})
    existing = {x["attributes"]["locale"]: x for x in (rl.json().get("data", []) if rl.status_code == 200 else [])}
    print(f"Existing appStoreVersionLocalizations: {list(existing.keys())}")

    all_locales = sorted(set(target_locales) | set(existing.keys()))
    repo_root = Path(__file__).resolve().parent.parent

    for locale in all_locales:
        is_tr = locale == "tr"
        attrs = TR_VERSION_LOC if is_tr else EN_VERSION_LOC
        if locale in existing:
            lid = existing[locale]["id"]
            rp = client.req(
                "PATCH",
                f"/appStoreVersionLocalizations/{lid}",
                body={"data": {"type": "appStoreVersionLocalizations", "id": lid, "attributes": attrs}},
            )
            print(f"PATCH versionLocalization ({locale}) -> {rp.status_code} {fmt_err(rp) if rp.status_code >= 300 else 'OK'}")
        else:
            rp = client.req(
                "POST",
                "/appStoreVersionLocalizations",
                body={
                    "data": {
                        "type": "appStoreVersionLocalizations",
                        "attributes": {"locale": locale, **attrs},
                        "relationships": {"appStoreVersion": {"data": {"type": "appStoreVersions", "id": ver_id}}},
                    }
                },
            )
            print(f"POST versionLocalization ({locale}) -> {rp.status_code} {fmt_err(rp) if rp.status_code >= 300 else 'OK'}")
            if rp.status_code not in (200, 201):
                continue
            lid = rp.json()["data"]["id"]

        # Upload localized screenshots (6.3" medium Dynamic Island = APP_IPHONE_61, 6.9" large = APP_IPHONE_67)
        ss_base = (repo_root / "screenshots") if is_tr else (repo_root / "screenshots" / "en")
        upload_screenshots_for_loc(client, lid, locale, "APP_IPHONE_67", ss_base / "iphone-6.9")
        upload_screenshots_for_loc(client, lid, locale, "APP_IPHONE_61", ss_base / "iphone-6.3")

    # 4. Sync App Store Review Details (demoAccountRequired=False, notes, contact)
    rr = client.req("GET", f"/appStoreVersions/{ver_id}/appStoreReviewDetail")
    if rr.status_code == 200 and rr.json().get("data"):
        rd = rr.json()["data"]
        rd_id = rd["id"]
        cur = rd.get("attributes", {})
        attrs = {
            "contactFirstName": cur.get("contactFirstName") or "Nihat",
            "contactLastName": "Apaydın",
            "contactEmail": SUPPORT_EMAIL,
            "demoAccountRequired": False,
            "notes": REVIEW_NOTES,
        }
        if cur.get("contactPhone"):
            attrs["contactPhone"] = cur["contactPhone"]
        rp = client.req(
            "PATCH",
            f"/appStoreReviewDetails/{rd_id}",
            body={"data": {"type": "appStoreReviewDetails", "id": rd_id, "attributes": attrs}},
        )
        print(f"PATCH appStoreReviewDetail -> {rp.status_code} {fmt_err(rp) if rp.status_code >= 300 else 'OK'}")
    else:
        print(f"GET appStoreReviewDetail -> {rr.status_code}")


def sync_testflight_metadata(client: ASCClient, app_id: str, target_locales: list):
    # 1. betaAppLocalizations (TR + EN)
    r = client.req("GET", f"/apps/{app_id}/betaAppLocalizations", params={"limit": 50})
    existing = {x["attributes"]["locale"]: x for x in (r.json().get("data", []) if r.status_code == 200 else [])}
    print(f"Existing betaAppLocalizations: {list(existing.keys())}")

    for locale in sorted(set(target_locales) | set(existing.keys())):
        attrs = TR_BETA_LOC if locale == "tr" else EN_BETA_LOC
        if locale in existing:
            lid = existing[locale]["id"]
            rp = client.req(
                "PATCH",
                f"/betaAppLocalizations/{lid}",
                body={"data": {"type": "betaAppLocalizations", "id": lid, "attributes": attrs}},
            )
            print(f"PATCH betaAppLocalization ({locale}) -> {rp.status_code} {fmt_err(rp) if rp.status_code >= 300 else 'OK'}")
        else:
            rp = client.req(
                "POST",
                "/betaAppLocalizations",
                body={
                    "data": {
                        "type": "betaAppLocalizations",
                        "attributes": {"locale": locale, **attrs},
                        "relationships": {"app": {"data": {"type": "apps", "id": app_id}}},
                    }
                },
            )
            print(f"POST betaAppLocalization ({locale}) -> {rp.status_code} {fmt_err(rp) if rp.status_code >= 300 else 'OK'}")

    # 2. betaAppReviewDetail
    rr = client.req("GET", f"/apps/{app_id}/betaAppReviewDetail")
    if rr.status_code == 200 and rr.json().get("data"):
        rd = rr.json()["data"]
        rd_id = rd["id"]
        cur = rd.get("attributes", {})
        attrs = {
            "contactFirstName": cur.get("contactFirstName") or "Nihat",
            "contactLastName": "Apaydın",
            "contactEmail": SUPPORT_EMAIL,
            "demoAccountRequired": False,
            "notes": REVIEW_NOTES,
        }
        if cur.get("contactPhone"):
            attrs["contactPhone"] = cur["contactPhone"]
        rp = client.req(
            "PATCH",
            f"/betaAppReviewDetails/{rd_id}",
            body={"data": {"type": "betaAppReviewDetails", "id": rd_id, "attributes": attrs}},
        )
        print(f"PATCH betaAppReviewDetail -> {rp.status_code} {fmt_err(rp) if rp.status_code >= 300 else 'OK'}")

    # 3. Ensure external TestFlight group has publicLinkEnabled=True
    rg = client.req("GET", f"/apps/{app_id}/betaGroups", params={"limit": 50})
    if rg.status_code == 200:
        for g in rg.json().get("data", []):
            a = g.get("attributes", {})
            if not a.get("isInternalGroup", False) and not a.get("publicLinkEnabled"):
                rp = client.req(
                    "PATCH",
                    f"/betaGroups/{g['id']}",
                    body={"data": {"type": "betaGroups", "id": g["id"], "attributes": {"publicLinkEnabled": True}}},
                )
                print(f"Enable publicLink on {a.get('name')} -> {rp.status_code} {fmt_err(rp) if rp.status_code >= 300 else 'OK'}")


def main():
    key_id = os.environ["ASC_API_KEY_ID"].strip()
    issuer_id = os.environ["ASC_API_ISSUER_ID"].strip()
    p8_b64 = os.environ["ASC_API_KEY_P8_BASE64"].strip().replace("\r", "").replace("\n", "").replace(" ", "")
    private_key_pem = base64.b64decode(p8_b64).decode("utf-8")

    client = ASCClient(key_id, issuer_id, private_key_pem)
    r = client.req("GET", "/apps", params={"filter[bundleId]": BUNDLE_ID})
    if r.status_code != 200 or not r.json().get("data"):
        raise RuntimeError(f"App lookup failed ({r.status_code}): {fmt_err(r)}")
    app = r.json()["data"][0]
    app_id = app["id"]
    print(f"App: {app['attributes'].get('name')} (id={app_id}, primaryLocale={app['attributes'].get('primaryLocale')})")

    locales = sync_app_info(client, app_id) or ["tr", "en-US", "en-GB"]
    sync_app_store_version(client, app_id, locales)
    sync_testflight_metadata(client, app_id, locales)
    print("APP STORE CONNECT METADATA SYNC COMPLETE")


if __name__ == "__main__":
    main()
