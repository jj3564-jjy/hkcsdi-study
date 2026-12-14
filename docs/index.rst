HKCSDI
======

Search Hong Kong's CSDI catalogue and retrieve vector data as pandas
DataFrames. Public examples require no key. Run **uv sync**
from the repository root to install the development dependencies.

Discover a dataset
------------------

A catalogue result describes a dataset. Each row in a layer represents
a feature. Inspect the available services before choosing a layer.

.. code-block:: python

   from hkcsdi import Client, MONUMENT, PLACE

   client = Client()
   hits = client.search("declared monuments", limit=2, page_size=1)
   print(hits[["identifier", "title"]])
   record = client.metadata(MONUMENT)
   print(client.layers(record))
   print(client.schema(record, 0)["fields"])
   monuments = client.query(record, fields=["NAME", "NAME_TC", "DISTRICT"])
   print(monuments.head())

Compare the same place IDs
--------------------------

Use original field names for input. The client lowercases output column
names. Supply bounds in west, south, east, north order in WGS84 degrees.
For REST, choose a numeric layer ID. For WFS, use the unprefixed type name.
When multiple layers exist, the client requires an explicit choice.

.. code-block:: python

   common = dict(item=PLACE, bbox=(114.1035, 22.2624, 114.253, 22.3215),
                 equals={"DISTRICT": "KT"}, fields=["OBJECTID", "DISTRICT"])
   tables = client.batch({
       "REST": dict(common, protocol="rest", layer=0),
       "WFS": dict(common, protocol="wfs", layer="GEO_PLACE_NAME"),
   })
   for label, table in tables.items():
       print(label, table.attrs["scanned"], len(table))
   assert sorted(tables["REST"].objectid) == sorted(tables["WFS"].objectid)

The example retrieved 17 features via REST and 92 via WFS. Both produced
the same 17 IDs in the sample run. REST applies the district condition
remotely. WFS applies it locally after spatial retrieval. Counts may change.
The executed notebook in examples/vignette.ipynb also compares direct OWSLib
requests. The counts do not measure elapsed time or bytes transferred.

Query options and failure modes
-------------------------------

* Pass a catalogue identifier or a metadata dictionary as the item.
  Use limit=None to request every catalogue match.
* The equals argument combines field conditions with AND. The fields
  argument selects columns. Set geometry=True to keep native geometry.
* Feature queries require a numeric count and stable IDs. The client checks
  for missing and repeated feature IDs and stops on incomplete retrieval.
* Catalogue pages may overlap. The client keeps unique IDs and can retry a
  small incomplete selection in a single request. Live updates can still
  change which records appear.
* An empty selection returns an empty DataFrame. Invalid field or layer
  choices can raise ValueError. Catch ServiceError for service failures and
  incomplete responses. WMS-only records cannot supply vector rows.

API reference
-------------

.. autoclass:: hkcsdi.Client
   :members:
   :inherited-members:

.. autoexception:: hkcsdi.ServiceError

Utility functions
-----------------

.. autofunction:: hkcsdi.download

.. autofunction:: hkcsdi.records

.. autofunction:: hkcsdi.xml

.. autofunction:: hkcsdi.data

.. autofunction:: hkcsdi.bounds
