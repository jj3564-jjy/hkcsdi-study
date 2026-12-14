"""Offline CSW regression tests using synthetic identifiers and responses."""
from unittest.mock import Mock

import pytest

from hkcsdi import Client, ServiceError


def page(ids, next_record, total):
    """Build a small CSW response with a one-based catalogue cursor."""
    records = "".join(
        f"<Record><identifier>{uid}</identifier></Record>" for uid in ids
    )
    return (
        '<GetRecordsResponse xmlns="http://www.opengis.net/cat/csw/2.0.2">'
        f'<SearchResults numberOfRecordsMatched="{total}" nextRecord="{next_record}">'
        f"{records}</SearchResults></GetRecordsResponse>"
    ).encode()


def test_overlapping_pages_request_only_two_more_records():
    # Reproduce two ten-row pages with two shared IDs and no missing IDs.
    fetch = Mock(side_effect=[
        page(range(1, 11), 11, 92),
        page(range(9, 19), 21, 92),
        page([19, 20], 23, 92),
    ])
    result = Client(fetch).search("building", limit=20, page_size=10)
    assert result.identifier.tolist() == [str(i) for i in range(1, 21)]
    requests = [call.args[1] for call in fetch.call_args_list]
    assert [(r["startPosition"], r["maxRecords"]) for r in requests] == [
        (1, 10), (11, 10), (21, 2)
    ]


def test_single_request_retry_replaces_incomplete_pages():
    fetch = Mock(side_effect=[
        page([1, 2], 3, 4), page([2, 3], -1, 4), page([4, 3, 2, 1], -1, 4)
    ])
    result = Client(fetch).search("building", limit=None, page_size=2)
    assert result.identifier.tolist() == ["4", "3", "2", "1"]
    params = fetch.call_args.args[1]
    assert (params["startPosition"], params["maxRecords"]) == (1, 4)


def test_incomplete_retry_raises_instead_of_returning_partial_data():
    fetch = Mock(side_effect=[
        page([1, 2], 3, 4), page([2, 3], -1, 4), page([1, 2, 2, 3], -1, 4)
    ])
    with pytest.raises(ServiceError, match="Incomplete catalogue"):
        Client(fetch).search("building", limit=None, page_size=2)
    assert fetch.call_count == 3


def test_blank_identifier_is_an_error():
    fetch = Mock(return_value=page(["   "], -1, 1))
    with pytest.raises(ServiceError, match="Missing catalogue ID"):
        Client(fetch).search("building")


def test_catalogue_size_change_is_detected():
    fetch = Mock(side_effect=[page([1, 2], 3, 4), page([3, 4], -1, 5)])
    with pytest.raises(ServiceError, match="Catalogue size changed"):
        Client(fetch).search("building", page_size=2)


def test_empty_search_stops_after_one_request():
    fetch = Mock(return_value=page([], -1, 0))
    result = Client(fetch).search("no matches", limit=None)
    assert result.empty and "identifier" in result.columns
    fetch.assert_called_once()


def test_stalled_cursor_does_not_loop():
    fetch = Mock(return_value=page([1, 2], 1, 4))
    with pytest.raises(ServiceError, match="Incomplete catalogue"):
        Client(fetch).search("building", page_size=2)
    fetch.assert_called_once()
