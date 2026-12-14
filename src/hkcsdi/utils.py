"""HTTP transport, response decoding and coordinate order."""
import json
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen
from xml.etree import ElementTree as ET

from .exceptions import ServiceError

BASE = "https://portal.csdi.gov.hk"


def download(url, params):
    """Fetch a public endpoint, retrying transient failures twice."""
    if not url.startswith(BASE + "/"):
        raise ValueError("Expected a CSDI URL")
    for attempt in range(3):
        try:
            with urlopen(url + "?" + urlencode(params), timeout=25) as response:
                return response.read()
        except (URLError, TimeoutError) as exc:
            if attempt == 2 or (isinstance(exc, HTTPError) and
                                exc.code not in (429, 500, 502, 503, 504)):
                raise ServiceError(str(exc)) from exc
            delay = getattr(exc, "headers", {}).get("Retry-After", "")
            time.sleep(int(delay) if delay.isdigit() else 2 ** attempt)


def xml(raw):
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        raise ServiceError("Expected XML") from exc
    if "Exception" in root.tag:
        raise ServiceError(" ".join(root.itertext())[:300])
    return root


def data(raw):
    try:
        obj = json.loads(raw)
    except ValueError as exc:
        raise ServiceError("Expected JSON or GeoJSON") from exc
    if not isinstance(obj, dict) or "error" in obj:
        raise ServiceError(str(obj)[:300])
    return obj


def bounds(box, protocol):
    if box is None:
        return {}
    w, s, e, n = box
    if not (-180 <= w < e <= 180 and -90 <= s < n <= 90):
        raise ValueError("Use (west, south, east, north) in degrees")
    if protocol == "wfs":
        return dict(bbox=f"{s},{w},{n},{e}")
    return dict(geometry=f"{w},{s},{e},{n}", geometryType="esriGeometryEnvelope",
                inSR=4326, spatialRel="esriSpatialRelIntersects")
