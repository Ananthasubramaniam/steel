from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_admin
from app.models.inventory import BatchStatus
from app.schemas.inventory import (
    InventoryBatchCreate,
    InventoryBatchRead,
    StockMovementCreate,
    StockMovementRead,
)
from app.services import inventory as inventory_service
from app.services import traceability as trace_service

router = APIRouter(prefix="/inventory", tags=["inventory"])


@router.get("/batches", response_model=list[InventoryBatchRead])
def list_batches(
    product_id: int | None = Query(default=None, gt=0),
    warehouse_id: int | None = Query(default=None, gt=0),
    status_filter: BatchStatus | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
) -> list[InventoryBatchRead]:
    return inventory_service.list_batches(
        db, product_id=product_id, warehouse_id=warehouse_id, status_filter=status_filter
    )


@router.post("/batches", response_model=InventoryBatchRead, status_code=status.HTTP_201_CREATED)
def create_batch(payload: InventoryBatchCreate, db: Session = Depends(get_db), _admin=Depends(get_current_admin)) -> InventoryBatchRead:
    return inventory_service.create_batch(db, payload)


@router.get("/batches/{batch_id}", response_model=InventoryBatchRead)
def get_batch(batch_id: int, db: Session = Depends(get_db)) -> InventoryBatchRead:
    return inventory_service.get_batch_or_404(db, batch_id)


@router.get("/batches/{batch_id}/qr")
def get_batch_qr(batch_id: int, db: Session = Depends(get_db)):
    batch = inventory_service.get_batch_or_404(db, batch_id)
    url = trace_service.build_public_verification_url(batch.traceability_code)
    png = trace_service.generate_qr_png_bytes(url)
    return Response(
        content=png,
        media_type="image/png",
        headers={"Content-Disposition": f'inline; filename="batch-{batch.batch_number}-qr.png"'},
    )


@router.get("/movements", response_model=list[StockMovementRead])
def list_movements(
    batch_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
    _admin=Depends(get_current_admin),
) -> list[StockMovementRead]:
    return inventory_service.list_movements(db, batch_id=batch_id)


@router.post("/movements", response_model=StockMovementRead, status_code=status.HTTP_201_CREATED)
def create_movement(payload: StockMovementCreate, db: Session = Depends(get_db), _admin=Depends(get_current_admin)) -> StockMovementRead:
    return inventory_service.record_movement(db, payload)
