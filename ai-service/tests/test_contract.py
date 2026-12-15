"""Vérifie que l'API expose bien les 6 opérations du contrat."""
from main import app

HTTP_METHODS = {"get", "post", "put", "delete"}


def test_6_operations():
    paths = app.openapi()["paths"]
    assert sum(1 for p in paths.values() for m in p if m in HTTP_METHODS) == 6
