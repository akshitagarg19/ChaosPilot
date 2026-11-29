"""Management adapter (server-side secret key only). VERIFY endpoint shapes against
your Flagsmith plan/version at https://docs.flagsmith.com/clients/rest before demo."""
import os, httpx
from .flagsmith_client import FLAG_NAME

BASE = os.getenv("FLAGSMITH_API_URL", "https://api.flagsmith.com/api/v1")


class FlagError(Exception):
    pass


def _h():
    scheme = os.getenv("FLAGSMITH_MGMT_AUTH_SCHEME", "Api-Key")  # use "Token" for personal tokens
    return {"Authorization": f"{scheme} {os.environ['FLAGSMITH_MGMT_KEY']}",
            "Content-Type": "application/json"}


def _req(method, path, **kw):
    r = httpx.request(method, f"{BASE}{path}", headers=_h(), timeout=15, **kw)
    if r.status_code >= 300:
        raise FlagError(f"{method} {path} -> {r.status_code}")
    return r.json()


def _feature():
    pid = os.environ["FLAGSMITH_PROJECT_ID"]
    res = _req("GET", f"/projects/{pid}/features/", params={"search": FLAG_NAME})["results"]
    for f in res:
        if f["name"] == FLAG_NAME:
            return f
    raise FlagError(f"feature {FLAG_NAME} not found")


def _state(feature_id):
    env = os.environ["FLAGSMITH_ENVIRONMENT_KEY"]
    res = _req("GET", f"/environments/{env}/featurestates/", params={"feature": feature_id})["results"]
    if not res:
        raise FlagError("feature state not found")
    return res[0]


def get_flag_configuration() -> dict:
    f = _feature()
    s = _state(f["id"])
    opts = {o["id"]: o["string_value"] for o in f.get("multivariate_options", [])}
    alloc = {opts[m["multivariate_feature_option"]]: m["percentage_allocation"]
             for m in s.get("multivariate_feature_state_values", [])}
    return {"flag": FLAG_NAME, "enabled": s["enabled"],
            "control_value": s.get("feature_state_value"), "allocations": alloc}


def apply_configuration(cfg: dict) -> None:
    f = _feature()
    s = _state(f["id"])
    ids = {o["string_value"]: o["id"] for o in f.get("multivariate_options", [])}
    mv = []
    for m in s.get("multivariate_feature_state_values", []):
        name = next(k for k, v in ids.items() if v == m["multivariate_feature_option"])
        mv.append({**m, "percentage_allocation": cfg["allocations"][name]})
    env = os.environ["FLAGSMITH_ENVIRONMENT_KEY"]
    _req("PATCH", f"/environments/{env}/featurestates/{s['id']}/",
         json={"enabled": cfg.get("enabled", True), "multivariate_feature_state_values": mv})
