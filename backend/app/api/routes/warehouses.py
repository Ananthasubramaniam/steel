from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_admin
from app.schemas.inventory import WarehouseCreate, WarehouseRead
from app.services import inventory as inventory_service

router = APIRouter(prefix="/warehouses", tags=["warehouses"])


@router.get("", response_model=list[WarehouseRead])
def list_warehouses(db: Session = Depends(get_db)) -> list[WarehouseRead]:
    return inventory_service.list_warehouses(db)


@router.post("", response_model=WarehouseRead, status_code=status.HTTP_201_CREATED)
def create_warehouse(payload: WarehouseCreate, db: Session = Depends(get_db), _admin=Depends(get_current_admin)) -> WarehouseRead:
    return inventory_service.create_warehouse(db, payload)
