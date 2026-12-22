import os
import time
import requests

BASE = "https://restapi.amap.com/v3"


def _load_env():
    if os.getenv("AMAP_KEY", "").strip():
        return
    env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    if not os.path.exists(env_path):
        return
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def _key():
    _load_env()
    key = os.getenv("AMAP_KEY", "").strip()
    if not key:
        raise RuntimeError("AMAP_KEY is empty, fill it in .env")
    return key


def _get(path, params, retries=6):
    params = dict(params)
    params["key"] = _key()
    last = None
    for i in range(retries):
        try:
            r = requests.get(BASE + path, params=params, timeout=15)
            data = r.json()
            if str(data.get("status")) == "1":
                return data
            last = data.get("info")
            if last and ("CUQPS" in last or "LIMIT" in last):
                time.sleep(0.6 * (i + 1))
                continue
        except Exception as e:
            last = str(e)
        time.sleep(1.0 * (i + 1))
    raise RuntimeError(f"amap request failed: {path} {last}")


def geocode(address, city=None):
    params = {"address": address, "output": "JSON"}
    if city:
        params["city"] = city
    data = _get("/geocode/geo", params)
    geos = data.get("geocodes") or []
    if not geos:
        return None
    loc = geos[0]["location"]
    lng, lat = [float(x) for x in loc.split(",")]
    return {"address": geos[0].get("formatted_address", address), "lng": lng, "lat": lat}


def around(lng, lat, keywords=None, types=None, radius=1000, pages=2, offset=25, city=None):
    out = []
    for page in range(1, pages + 1):
        params = {
            "location": f"{lng:.6f},{lat:.6f}",
            "radius": radius,
            "offset": offset,
            "page": page,
            "sortrule": "distance",
            "output": "JSON",
        }
        if keywords:
            params["keywords"] = keywords
        if types:
            params["types"] = types
        if city:
            params["city"] = city
        data = _get("/place/around", params)
        pois = data.get("pois") or []
        if not pois:
            break
        for p in pois:
            loc = p.get("location", "")
            if "," not in loc:
                continue
            plng, plat = [float(x) for x in loc.split(",")]
            out.append(
                {
                    "id": p.get("id"),
                    "name": p.get("name"),
                    "type": p.get("type"),
                    "typecode": p.get("typecode"),
                    "address": p.get("address"),
                    "lng": plng,
                    "lat": plat,
                    "distance_m": float(p.get("distance") or 0),
                }
            )
        if len(pois) < offset:
            break
        time.sleep(0.3)
    return out


def walk_distance(origin_lng, origin_lat, dest_lng, dest_lat):
    params = {
        "origin": f"{origin_lng:.6f},{origin_lat:.6f}",
        "destination": f"{dest_lng:.6f},{dest_lat:.6f}",
    }
    try:
        data = _get("/direction/walking", params)
        paths = data.get("route", {}).get("paths") or []
        if not paths:
            return None
        return float(paths[0]["distance"])
    except Exception:
        return None
