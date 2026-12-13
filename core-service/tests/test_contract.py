"""Vérifie que l'API expose bien les 21 opérations du contrat."""
from main import app

HTTP_METHODS = {"get", "post", "put", "delete"}


def test_21_operations():
    paths = app.openapi()["paths"]
    count = sum(1 for p in paths.values() for method in p if method in HTTP_METHODS)
    assert count == 21
