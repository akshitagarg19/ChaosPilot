import time
from backend.services.mock_service import validate_product

class Cache:
    def __init__(self, ttl=60):
        self.ttl = ttl
        self.items = {}

    def put(self, product_id, value):
        if validate_product(value, product_id):
            self.items[product_id] = (time.monotonic(), value.copy())

    def get(self, product_id):
        entry = self.items.get(product_id)
        if entry and time.monotonic()-entry[0] <= self.ttl and validate_product(entry[1], product_id):
            return entry[1].copy()
        return None
