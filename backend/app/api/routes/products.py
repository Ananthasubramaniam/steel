from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_admin
from app.schemas.inventory import ProductCreate, ProductRead, ProductUpdate
from app.services import inventory as inventory_service

router = APIRouter(prefix="/products", tags=["products"])


@router.get("", response_model=list[ProductRead])
def list_products(db: Session = Depends(get_db)) -> list[ProductRead]:
    # Auth enforced at app level for portal; keep readable for authenticated users.
    return inventory_service.list_products(db)


@router.post("", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
def create_product(payload: ProductCreate, db: Session = Depends(get_db), _admin=Depends(get_current_admin)) -> ProductRead:
    return inventory_service.create_product(db, payload)


@router.patch("/{product_id}", response_model=ProductRead)
def update_product(
    product_id: int,
    payload: ProductUpdate,
    db: Session = Depends(get_db),
    _admin=Depends(get_current_admin),
) -> ProductRead:
    return inventory_service.update_product(db, product_id, payload)
