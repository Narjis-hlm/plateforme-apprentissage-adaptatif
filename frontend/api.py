"""Client HTTP du core-service (seul point d’entrée du frontend)."""
import os

import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://core-service:8000").rstrip("/")


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def _error_from(resp: requests.Response) -> tuple[str, str]:
    """Extrait (code, message) : format du contrat {code, message} ou format standard FastAPI {detail}."""
    try:
        data = resp.json()
    except ValueError:
        return "error", f"Erreur {resp.status_code}"
    if isinstance(data, dict) and "message" in data:
        return data.get("code", "error"), data["message"]
    detail = data.get("detail") if isinstance(data, dict) else None
    if isinstance(detail, list):
        parts = [f"{'.'.join(str(x) for x in d.get('loc', [])[1:])} : {d.get('msg')}" for d in detail]
        return "validation_error", " ; ".join(parts)
    return "error", str(detail or resp.text)


def request(method: str, path: str, auth: bool = True, timeout: float = 60, raw: bool = False, **kwargs):
    headers = {}
    token = st.session_state.get("token")
    if auth and token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        resp = requests.request(method, f"{API_URL}{path}", headers=headers, timeout=timeout, **kwargs)
    except requests.Timeout:
        raise ApiError(0, "timeout", "Le serveur met trop de temps à répondre. Réessayez dans un instant.")
    except requests.RequestException:
        raise ApiError(0, "unreachable", "Impossible de joindre le serveur (core-service).")
    if resp.status_code == 401 and auth and token:
        raise ApiError(401, "session_expired", "Session expirée : veuillez vous reconnecter.")
    if resp.status_code >= 400:
        code, message = _error_from(resp)
        raise ApiError(resp.status_code, code, message)
    if raw:
        return resp.content
    if resp.status_code == 204 or not resp.content:
        return None
    return resp.json()


def get(path, **kw):
    return request("GET", path, **kw)


def post(path, **kw):
    return request("POST", path, **kw)


def put(path, **kw):
    return request("PUT", path, **kw)


def delete(path, **kw):
    return request("DELETE", path, **kw)
