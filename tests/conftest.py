import pytest
from pipeline.registry import build_model_schema
from testdata.generate import (
    WEBSHOP_EXTRAS,
    WEBSHOP_PROFILE,
    generate_customers,
    generate_orders,
    make_source,
)

@pytest.fixture(scope="session")
def schema():
    return build_model_schema("sales")

@pytest.fixture
def make_webshop():
    """Factory: builds a messy webshop-source. Parameters dictated by size and mess"""

    def _make(n_orders=500, seed=42, **mess):
        products = [
            {"code": f"P{i:04d}", "name": f"Product {i}", "price": round(1 + i * 0.37, 2)}
            for i in range(50)
        ]
        customers = generate_customers(40, seed=seed)
        orders = generate_orders(n_orders, customers, products, seed=seed)
        return make_source(orders, WEBSHOP_PROFILE, WEBSHOP_EXTRAS, seed=seed, **mess)

    return _make