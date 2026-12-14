# Hong Kong CSDI API validation

## Can REST and WFS recover the same places?

Yes for the tested area. On 14 December 2026, the Python live check returned the same 17 object IDs through both protocols. It also checked that every point was inside the rectangle and every district code was KT. The counts below describe this run and may change as the catalogue is updated.

| Query path | Features retrieved by the client | Rows after filtering | District selection |
|---|---:|---:|---|
| ArcGIS REST, layer 0 | 17 | 17 | Server |
| WFS 2.0, GEO_PLACE_NAME | 92 | 17 | Python |

The bounding box was (114.1035, 22.2624, 114.2530, 22.3215) in WGS84, ordered west, south, east, north. REST accepted this order. The WFS request used south, west, north, east. Both returned points in longitude, latitude order. REST transferred 75 fewer feature records for this query. No server processing time or byte volume was measured.

## Discovery and pagination

The CSW search for building returned four distinct identifiers with a page size of two. In a separate diagnostic, two ten-record pages starting at positions 1 and 11 shared two identifiers. Neither page contained a missing identifier. The cause of the overlap is unknown.

The client follows nextRecord, keeps each identifier once and requests more rows until it reaches the target. When pagination ends early after multiple pages, it retries selections of up to 100 records in one request. If it still cannot reach the target, it raises an error. A unique row count alone cannot guarantee stable ranking across requests.

The Place Name record advertised GEO_PLACE_NAME and PLACE_NAME through WFS. The example explicitly selects GEO_PLACE_NAME to match REST layer 0. Some catalogue records advertise only WMS, so discovery does not imply vector access.

## Filtering and data quality

In browser checks on 13 December, one WFS equality filter was blocked and a propertyName request returned extra attributes with missing coordinates. The client therefore applies WFS equality and field selection locally after spatial retrieval. These observations concern the tested service and do not establish a general WFS limitation.

The Python check also confirmed an empty REST result for district ZZZZ and retrieved 174 declared monuments in pages of up to 100. Traditional Chinese names included 蒲台石刻 and 佛頭洲稅關遺址. Public requests required no API key.

## Reproduction

Run these commands from the package directory with the complete source and tests present.

    uv run pytest -q
    uv run python examples/check_live.py

The offline suite uses a small feature sample and mocked responses. The live script compares sorted object IDs, checks bounds and validates the second dataset. It does not assume a fixed number of matching places.

## Sources

- [CSDI catalogue and geospatial service documentation](https://portal.csdi.gov.hk/csdi-webpage/doc/GeoSpatialServices/)
- [Place Name metadata](https://portal.csdi.gov.hk/geoportal/csw?service=CSW&version=2.0.2&request=GetRecordById&elementSetName=full&id=landsd_rcd_1648571595120_89752)
- [Declared monuments with image](https://data.gov.hk/en-data/dataset/hk-devb-amo-declared-monuments-with-image)
