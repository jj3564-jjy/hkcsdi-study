"""Unified REST and WFS feature queries."""
import json
import re

import pandas as pd

from .catalogue import Catalogue
from .exceptions import ServiceError
from .utils import bounds, data, xml


class Client(Catalogue):
    """Discover datasets and retrieve records using an optional custom transport."""

    def query(self, item, layer=None, *, protocol="rest", bbox=None,
              equals=None, fields=None, page_size=500, geometry=False):
        """Retrieve all matching rows. Use exact source field names and WGS84 bounds.

        REST pushes equality and projection to the server. WFS applies both
        locally after collecting the spatial subset. Geometry stays native.
        """
        if not 1 <= page_size <= 10000 or isinstance(fields, str) or fields == []:
            raise ValueError("Check page_size and fields")
        spatial = bounds(bbox, protocol)
        item = self.metadata(item) if isinstance(item, str) else item
        url = self._url(item, protocol)
        if layer is None:
            choices = self.layers(item, protocol)
            if len(choices) != 1:
                raise ValueError(f"Specify one layer from {choices}")
            layer = next(iter(choices))
        equals = equals or {}
        info = self.schema(item, layer, protocol)
        rest = protocol == "rest"
        names = [x["name"] for x in (info["fields"] if rest else info) if "name" in x]
        for key in list(equals) + list(fields or []):
            if key not in names or not re.fullmatch(r"[A-Za-z_]\w*", key):
                raise ValueError(f"Unknown or unsupported field {key}")
        if rest:
            oid = info.get("objectIdField") or next(
                x["name"] for x in info["fields"] if x["type"] == "esriFieldTypeOID")
            clauses = []
            for k, v in equals.items():
                if v is None:
                    clauses.append(k + " IS NULL")
                elif type(v) in (int, float):
                    clauses.append(f"{k} = {json.dumps(v, allow_nan=False)}")
                else:
                    clauses.append(k + " = '" + str(v).replace("'", "''") + "'")
            url += f"/{int(layer)}/query"
            params = dict(f="json", where=" AND ".join(clauses) or "1=1", **spatial)
            count = data(self.fetch(url, dict(params, returnCountOnly="true")))["count"]
            page_size = min(page_size, info.get("maxRecordCount", 1000))
            paging = info.get("advancedQueryCapabilities", {}).get("supportsPagination", False)
            if count > page_size and not paging:
                raise ServiceError("Layer cannot safely page this selection")
            projection = list(dict.fromkeys([oid] + list(fields or [])))
            params.update(outFields=",".join(projection) if fields else "*",
                          returnGeometry=str(geometry).lower(), outSR=4326)
            if paging:
                params.update(orderByFields=oid, resultRecordCount=page_size)
        else:
            params = dict(service="WFS", version="2.0.0", request="GetFeature",
                          typeNames=layer, srsName="EPSG:4326", **spatial)
            hits = xml(self.fetch(url, dict(params, resultType="hits")))
            if not hits.get("numberMatched", "").isdigit():
                raise ServiceError("WFS did not supply a numeric count")
            count = int(hits.get("numberMatched"))
            params.update(outputFormat="GeoJSON", count=page_size)
        seen, rows = set(), []
        while len(seen) < count:
            if not rest or paging:
                params["resultOffset" if rest else "startIndex"] = len(seen)
            features = data(self.fetch(url, params.copy())).get("features")
            if not features:
                raise ServiceError("Empty page before expected count")
            for feature in features:
                row = feature["attributes" if rest else "properties"]
                uid = row.get(oid) if rest else (feature.get("id") or row.get("GmlID") or row.get("OBJECTID"))
                if uid is None or uid in seen:
                    raise ServiceError("Missing or repeated feature ID")
                seen.add(uid)
                if not rest and any(row[k] != v for k, v in equals.items()):
                    continue
                output = {k: row[k] for k in fields} if fields else dict(row)
                if geometry:
                    output["geometry"] = feature.get("geometry")
                rows.append(output)
            if rest and not paging and len(seen) < count:
                raise ServiceError("Truncated response")
        if len(seen) != count:
            raise ServiceError("Feature count changed during retrieval")
        frame = pd.DataFrame(rows) if rows else pd.DataFrame(
            columns=list(fields or names) + (["geometry"] if geometry else []))
        frame.columns = [c.strip().lower() for c in frame.columns]
        if not frame.columns.is_unique:
            raise ServiceError("Column collision after normalization")
        frame.attrs.update(protocol=protocol, scanned=count, layer=layer,
                           selection="server" if rest else "local", endpoint=url)
        return frame

    def batch(self, jobs):
        """Run a mapping of named query argument dictionaries sequentially."""
        return {name: self.query(**args) for name, args in jobs.items()}
