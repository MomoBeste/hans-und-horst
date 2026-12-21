"""Veröffentlicht ein Reel über die offizielle Instagram API (Instagram Login)."""
import os
import time

import requests

# Unified Login (Standard) nutzt graph.facebook.com, der ältere Instagram-Login graph.instagram.com
HOST = os.environ.get("IG_API_HOST") or "graph.facebook.com"
API = f"https://{HOST}/{os.environ.get('IG_API_VERSION') or 'v26.0'}"


def _check(r: requests.Response) -> dict:
    data = r.json() if r.content else {}
    if r.status_code >= 400 or "error" in data:
        raise RuntimeError(f"Instagram-API-Fehler ({r.status_code}): {data}")
    return data


def _create_container(user_id: str, token: str, video_url: str, caption: str, ai_label: bool) -> str:
    params = {
        "media_type": "REELS",
        "video_url": video_url,
        "caption": caption,
        "share_to_feed": "true",
        "access_token": token,
    }
    if ai_label:
        params["is_ai_generated"] = "true"
    r = requests.post(f"{API}/{user_id}/media", data=params, timeout=60)
    if r.status_code >= 400 and ai_label and "is_ai_generated" in r.text:
        params.pop("is_ai_generated")  # ältere API-Version kennt den Parameter nicht
        r = requests.post(f"{API}/{user_id}/media", data=params, timeout=60)
    return _check(r)["id"]


def _wait_until_ready(container_id: str, token: str, max_minutes: int = 15) -> None:
    deadline = time.time() + max_minutes * 60
    while time.time() < deadline:
        data = _check(requests.get(f"{API}/{container_id}",
                                   params={"fields": "status_code,status", "access_token": token},
                                   timeout=30))
        status = data.get("status_code")
        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram konnte das Video nicht verarbeiten: {data}")
        time.sleep(15)
    raise TimeoutError("Instagram hat das Video nicht rechtzeitig verarbeitet.")


def publish_reel(video_url_provider, caption: str, ai_label: bool = True) -> dict:
    """video_url_provider: Funktion, die eine frische, öffentlich abrufbare Video-URL liefert."""
    user_id = os.environ["IG_USER_ID"]
    token = os.environ["IG_ACCESS_TOKEN"]

    last_error = None
    for versuch in range(2):
        try:
            container = _create_container(user_id, token, video_url_provider(), caption, ai_label)
            _wait_until_ready(container, token)
            media = _check(requests.post(f"{API}/{user_id}/media_publish",
                                         data={"creation_id": container, "access_token": token},
                                         timeout=60))
            info = _check(requests.get(f"{API}/{media['id']}",
                                       params={"fields": "permalink", "access_token": token},
                                       timeout=30))
            return {"media_id": media["id"], "permalink": info.get("permalink")}
        except RuntimeError as e:
            last_error = e
            print(f"Versuch {versuch + 1} fehlgeschlagen: {e}")
            time.sleep(20)
    raise last_error


def refresh_token() -> str | None:
    """Verlängert den Token beim älteren Instagram-Login. Bei Unified Login nicht nötig/möglich."""
    if HOST != "graph.instagram.com":
        return None
    token = os.environ["IG_ACCESS_TOKEN"]
    r = requests.get("https://graph.instagram.com/refresh_access_token",
                     params={"grant_type": "ig_refresh_token", "access_token": token}, timeout=30)
    if r.status_code != 200:
        print(f"Token-Verlängerung nicht möglich: {r.text}")
        return None
    return r.json().get("access_token")
