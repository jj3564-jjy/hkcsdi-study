# HKCSDI | Modern Data Structures • Option A

Can a researcher change protocols without changing the meaning of a spatial query? This teaching package combines Hong Kong catalogue discovery with two vector retrieval paths. Read [the API audit](API_Audit.md) for observed results and limitations.

## Project Resources

- [GitHub Repository](https://github.com/jj3564-jjy/hkcsdi-study)
- [TestPyPI Package](https://test.pypi.org/project/hkcsdi-study/)
- [Online Documentation](https://hkcsdi-study.readthedocs.io/en/latest/)

## Installation

HKCSDI requires Python 3.10 or higher and pandas 2.0 or higher.

Install pandas from PyPI, then install HKCSDI from TestPyPI.

```bash
pip install "pandas>=2"
pip install --index-url https://test.pypi.org/simple/ --no-deps hkcsdi-study==0.1.0
```

The package can then be imported using:

```python
from hkcsdi import Client

client = Client()
```

No API key is required to access the public CSDI services
demonstrated in this project.

## Run from this folder

    uv sync
    uv run pytest -q
    uv run python examples/check_live.py
    uv run jupyter lab examples/vignette.ipynb
    uv run sphinx-build -W -b html docs docs/_build
    uv build

Run these commands from the root of this repository. Only the live check and optional notebook sections contact CSDI after installation. Public examples required no key. See the [executed notebook](examples/vignette.ipynb) for the comparison with OWSLib.

## Quick start

    from hkcsdi import Client, MONUMENT
    c = Client()
    print(c.search("declared monuments"))
    record = c.metadata(MONUMENT)
    print(c.layers(record))
    df = c.query(record, fields=["NAME", "NAME_TC", "DISTRICT"])
    print(df.head(), df.attrs)

Pass an identifier or a search row converted with .to_dict(). Specify a layer if several exist. Use schema(record, 0) on the client to inspect REST fields. For WFS pass the unprefixed type name and protocol="wfs". Batch accepts named query dictionaries and stops on the first failure.

## Decisions and limits

- WMS-only records cannot supply vector rows. The client targets public CSDI FeatureServer and WFS 2.0 layers with stable IDs and numeric counts.
- Bounds mean west, south, east, north in WGS84. Native geometry is optional. Column names become lowercase. Use original field names for inputs.
- REST applies equality and projection remotely. WFS applies them locally after spatial retrieval. Restrict the box first. Case, null and type comparisons can vary between Python and the server.
- Check the expected count, advance by actual page length and reject repeated IDs or incomplete pages. Concurrent edits can still change results. No snapshot isolation.
- A 25-second timeout applies per request. Transient failures get at most two retries. No universal quota is assumed.
- Catalogue matches are deduplicated across pages. Duplicate feature IDs cause an error.

## What the comparison shows

The executed notebook compared REST, WFS and direct OWSLib requests for the same rectangle and district. All three returned the same 17 place IDs. REST retrieved 17 features and both WFS paths retrieved 92 before local filtering. The 75-record difference reflects where the district condition was applied. It does not establish a speed advantage. OWSLib warned that the requested EPSG:4326 output was absent from the layer's advertised coordinate systems.

## Data attribution

The MIT license covers original code. The two features in tests/places.json are an excerpt from Lands Department, Hong Kong SAR Government, Place Name via CSDI. Source data retain their own terms.
