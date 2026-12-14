"""Synthetic transport responses, plus a small excerpt of real WFS data."""
import json
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError

import pytest
from hkcsdi import BASE, Client, ServiceError, download

ITEM = {"featureserver": BASE+"/rest", "wfs": BASE+"/wfs"}
INFO = {"fields": [{"name":"OBJECTID","type":"esriFieldTypeOID"},{"name":"NAME"}],
        "advancedQueryCapabilities":{"supportsPagination": True}, "maxRecordCount":1}


def replay(*responses):
    return Client(Mock(side_effect=[x if isinstance(x,str) else json.dumps(x) for x in responses]))


def page(i):
    return {"features":[{"attributes":{"OBJECTID":i,"NAME":"古蹟"}}]}


def catalogue(i, nxt):
    return f"""<root xmlns:c="urn:test"><c:SearchResults numberOfRecordsMatched="2"
    nextRecord="{nxt}"><c:Record><c:identifier>{i}</c:identifier>
    <c:references scheme="WFS">{BASE}/wfs?request=GetCapabilities</c:references>
    </c:Record></c:SearchResults></root>"""


def test_search():
    c = replay(catalogue(1,2), catalogue(2,-1))
    frame = c.search("building", page_size=1)
    assert frame.identifier.tolist() == ["1","2"]
    assert c.fetch.call_args.args[1]["startPosition"] == 2


def test_metadata():
    assert replay(catalogue(1,-1)).metadata("1")["wfs"] == ITEM["wfs"]


def test_stall():
    with pytest.raises(ServiceError):
        replay(catalogue(1,-1)).search("building")


def test_rest():
    c = replay({"layers":[{"name":"DM","id":0}]}, INFO, {"count":2},page(1),page(2))
    df = c.query(ITEM, fields=["NAME"], equals={"NAME":"O'Brien"},bbox=(114,22,115,23))
    p = c.fetch.call_args.args[1]
    assert p["where"] == "NAME = 'O''Brien'" and p["resultOffset"] == 1
    assert p["geometry"] == "114,22,115,23" and p["outFields"] == "OBJECTID,NAME"
    assert df.name.tolist() == ["古蹟"]*2 and list(df) == ["name"]


def test_empty():
    assert replay(INFO, {"count":0}).query(ITEM,0,fields=["NAME"]).empty


@pytest.mark.parametrize("last",[page(1),{"features":[]},{"error":{"message":"bad"}},"<html>"])
def test_bad_page(last):
    with pytest.raises(ServiceError):
        replay(INFO,{"count":2},page(1),last).query(ITEM,0)


def test_wfs():
    fixture = Path(__file__).with_name("places.json").read_text()
    c = replay('<r><FeatureType><Name>csdi:GEO_PLACE_NAME</Name></FeatureType></r>',
               '<r><sequence><element name="DISTRICT"/></sequence></r>',
               '<FeatureCollection numberMatched="2"/>', fixture)
    df = c.query(ITEM, protocol="wfs", bbox=(114,22,115,23),
                 equals={"DISTRICT":"KT"}, fields=["DISTRICT"])
    assert df.to_dict("records") == [{"district":"KT"}]
    assert df.attrs["scanned"] == 2
    assert c.fetch.call_args.args[1]["bbox"] == "22,114,23,115"
    assert "outputFormat" not in c.fetch.call_args_list[2].args[1]


def test_unsupported():
    with pytest.raises(ServiceError):
        Client().query({"wms":"only"})


def test_invalid():
    with pytest.raises(ValueError):
        replay(INFO).query(ITEM,0,fields=["unknown"])
    with pytest.raises(ValueError):
        Client().query(ITEM,0,bbox=(22,114,23,115))


def test_retry():
    with patch("hkcsdi.utils.time.sleep"), patch("hkcsdi.utils.urlopen",side_effect=HTTPError(
            BASE,429,"busy",{},None)) as mock, pytest.raises(ServiceError):
        download(BASE+"/test",{})
    assert mock.call_count == 3
