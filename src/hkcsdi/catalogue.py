"""Catalogue records and discovery of vector endpoints and schemas."""
import pandas as pd

from .exceptions import ServiceError
from .utils import BASE, data, download, xml

PLACE = "landsd_rcd_1648571595120_89752"
MONUMENT = "devb_wb_rcd_1639040299687_46105"


def records(root):
    """Yield multilingual metadata and service URLs from CSW XML."""
    for item in root.findall(".//{*}Record"):
        row = {k: item.findtext("{*}" + k) for k in
               ("identifier", "title", "title_tc", "title_sc", "creator", "modified", "abstract")}
        for ref in item.findall("{*}references"):
            scheme = ref.get("scheme", "").lower()
            if scheme in ("featureserver", "wfs", "wms") and ref.text:
                row[scheme] = ref.text.strip().split("?")[0].rstrip("/")
        yield row


class Catalogue:
    """Discover CSDI datasets and inspect their advertised layers."""

    def __init__(self, fetch=download):
        self.fetch = fetch

    def _catalogue(self, request, **params):
        return xml(self.fetch(BASE + "/geoportal/csw", dict(
            service="CSW", version="2.0.2", request=request, elementSetName="full", **params)))

    def search(self, keyword, limit=20, page_size=10):
        """Search full catalogue records. Use limit=None to follow all pages."""
        if not keyword.strip() or page_size < 1 or (limit is not None and limit < 1):
            raise ValueError("Provide a keyword and positive sizes")
        start, rows, seen = 1, [], set()
        total = None
        retry_single = False
        while True:
            size = page_size if limit is None else min(page_size, limit - len(rows))
            if retry_single:
                size = target
            root = self._catalogue("GetRecords", q=keyword, resultType="results",
                                   typeNames="csw:Record", startPosition=start,
                                   outputSchema="http://www.opengis.net/cat/csw/2.0.2",
                                   maxRecords=size)
            result = root.find(".//{*}SearchResults")
            if result is None:
                raise ServiceError("Missing SearchResults")
            matched = int(result.attrib["numberOfRecordsMatched"])
            if total is not None and matched != total:
                raise ServiceError("Catalogue size changed during pagination")
            total = matched
            target = min(total, limit or total)
            for row in records(result):
                uid = (row["identifier"] or "").strip()
                if not uid:
                    raise ServiceError("Missing catalogue ID")
                if uid in seen:
                    continue
                row["identifier"] = uid
                seen.add(uid)
                rows.append(row)
            if len(rows) >= target:
                break
            nxt = int(result.get("nextRecord", "-1"))
            if not retry_single and start < nxt <= total:
                start = nxt
                continue
            # Overlapping pages may omit records. Retry a small selection
            # in one request, never combining two different result sets.
            if not retry_single and start > 1 and target <= 100:
                retry_single = True
                start, rows, seen = 1, [], set()
                continue
            raise ServiceError(f"Incomplete catalogue: {len(rows)} unique IDs of {target}")
        return pd.DataFrame(rows[:limit]) if rows else pd.DataFrame(columns=["identifier", "title"])

    def metadata(self, identifier):
        """Return one record, including advertised service URLs."""
        row = next(records(self._catalogue("GetRecordById", id=identifier)), None)
        if not row or row["identifier"] != identifier:
            raise ServiceError(f"Record unavailable: {identifier}")
        return row

    def _url(self, item, protocol):
        if protocol not in ("rest", "wfs"):
            raise ValueError("Choose rest or wfs")
        row = self.metadata(item) if isinstance(item, str) else item
        key = "featureserver" if protocol == "rest" else "wfs"
        if not isinstance(row.get(key), str):
            raise ServiceError(f"No advertised {protocol} vector endpoint")
        return row[key]

    def layers(self, item, protocol="rest"):
        """Map REST IDs or WFS type names to layer titles."""
        url = self._url(item, protocol)
        if protocol == "rest":
            return {x["id"]: x["name"] for x in data(self.fetch(url, {"f": "json"}))["layers"]}
        root = xml(self.fetch(url, dict(service="WFS", version="2.0.0", request="GetCapabilities")))
        return {x.findtext("{*}Name").split(":")[-1]: x.findtext("{*}Title")
                for x in root.findall(".//{*}FeatureType")}

    def schema(self, item, layer, protocol="rest"):
        """Return raw REST layer metadata or WFS field definitions."""
        url = self._url(item, protocol)
        if protocol == "rest":
            return data(self.fetch(f"{url}/{int(layer)}", {"f": "json"}))
        root = xml(self.fetch(url, dict(service="WFS", version="2.0.0",
                                        request="DescribeFeatureType", typeNames=layer)))
        return [x.attrib for x in root.findall(".//{*}sequence/{*}element")]
