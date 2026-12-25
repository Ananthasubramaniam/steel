from fastapi import APIRouter

from app.api.routes import auth, health, inventory, orders, products, quotations, traceability, warehouses, customers, certificates

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(products.router)
api_router.include_router(warehouses.router)
api_router.include_router(inventory.router)
api_router.include_router(quotations.router)
api_router.include_router(orders.router)
api_router.include_router(traceability.router)
api_router.include_router(customers.router)
api_router.include_router(certificates.router)
