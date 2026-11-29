from backend.services.failure_simulator import FailureSimulator
PRODUCTS={i:dict(id=i,name=n,price=p,version=1) for i,(n,p) in enumerate([('Wireless Headphones',2499),('Mechanical Keyboard',3499),('Wireless Mouse',999),('USB-C Hub',1999),('Portable Speaker',2999)],1)}
class ProductNotFound(Exception): pass
class MockCatalogueService:
    def __init__(self,scenario='healthy',seed=42): self.simulator=FailureSimulator(scenario,seed)
    async def get_product(self,product_id,request_id,attempt=0):
        if product_id not in PRODUCTS: raise ProductNotFound(f'Product {product_id} not found')
        await self.simulator.simulate(request_id,attempt)
        return PRODUCTS[product_id].copy()
def validate_product(response,product_id): return product_id in PRODUCTS and isinstance(response,dict) and response==PRODUCTS[product_id]
