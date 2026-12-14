"""Recheck behavior against mutable public data. Run from the project root."""
from hkcsdi import Client, MONUMENT, PLACE

c = Client()
catalog = c.search("building", limit=4, page_size=2)
assert len(catalog) == 4 and catalog.identifier.is_unique
print(catalog[["identifier","title"]])
item = c.metadata(PLACE)
print(c.layers(item), c.layers(item,"wfs"))
box = (114.1035,22.2624,114.253,22.3215)
args = dict(item=item, bbox=box, equals={"DISTRICT":"KT"},
            fields=["OBJECTID","DISTRICT","PLACE_TYPE"], page_size=20, geometry=True)
a = c.query(**dict(args, page_size=10))
b = c.query(
    **args,
    protocol="wfs",
    layer="GEO_PLACE_NAME"
)
for df in (a,b):
    print(df.attrs, len(df))
    assert len(df) and df.district.eq("KT").all()
    for point in df.geometry:
        x,y = point["coordinates"] if "coordinates" in point else (point["x"],point["y"])
        assert box[0] <= x <= box[2] and box[1] <= y <= box[3]
assert sorted(a.objectid) == sorted(b.objectid)
assert c.query(**dict(args, equals={"DISTRICT":"ZZZZ"})).empty
dm = c.query(MONUMENT,fields=["NAME","NAME_TC","DISTRICT"],page_size=100)
print(len(dm), dm.head())
assert dm.name_tc.notna().any()
