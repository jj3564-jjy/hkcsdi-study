"""Catalogue discovery and checked vector queries for Hong Kong CSDI."""
from .catalogue import MONUMENT, PLACE, records
from .client import Client
from .exceptions import ServiceError
from .utils import BASE, bounds, data, download, xml

__all__ = [
    "BASE", "MONUMENT", "PLACE", "Client", "ServiceError",
    "bounds", "data", "download", "records", "xml",
]
