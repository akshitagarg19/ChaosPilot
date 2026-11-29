from backend.services.failure_simulator import (
    FailureSimulator
)


PRODUCTS = {
    1: {
        "id": 1,
        "name": "Wireless Headphones",
        "price": 2499,
        "version": 1
    },
    2: {
        "id": 2,
        "name": "Mechanical Keyboard",
        "price": 3499,
        "version": 1
    },
    3: {
        "id": 3,
        "name": "Wireless Mouse",
        "price": 999,
        "version": 1
    },
    4: {
        "id": 4,
        "name": "USB-C Hub",
        "price": 1999,
        "version": 1
    },
    5: {
        "id": 5,
        "name": "Portable Speaker",
        "price": 2999,
        "version": 1
    }
}


class ProductNotFound(Exception):
    pass


class MockCatalogueService:

    def __init__(
        self,
        scenario: str = "healthy",
        seed: int = 42
    ):
        self.simulator = FailureSimulator(
            scenario, seed
        )

    async def get_product(
        self,
        product_id: int,
        request_id: str,
        attempt: int = 0
    ):
        if product_id not in PRODUCTS:
            raise ProductNotFound(
                f"Product {product_id} not found"
            )

        await self.simulator.simulate(
            request_id, attempt
        )

        return PRODUCTS[product_id].copy()


def validate_product(response, product_id: int):
    expected = PRODUCTS.get(product_id)

    if expected is None:
        return False

    return (
        isinstance(response, dict)
        and response == expected
    )