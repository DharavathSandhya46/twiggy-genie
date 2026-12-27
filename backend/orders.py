
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import (
    Column, Integer, String, Text, DateTime, ForeignKey, update
)
from sqlalchemy.orm import Session
from pydantic import BaseModel
from datetime import datetime, timedelta
import json
import secrets

from auth import Base, engine, get_db, get_current_user, User
from cart import CartItem, validate_diet, validate_allergens

router = APIRouter(prefix="/api/orders", tags=["Orders"])


# ==================================================
# DATABASE MODELS
# ==================================================

class OrderConfirmation(Base):
    __tablename__ = "order_confirmations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    confirmation_id = Column(String, unique=True, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    used = Column(Integer, default=0)


class OrderConfirmationSnapshot(Base):
    __tablename__ = "order_confirmation_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    confirmation_id = Column(String, unique=True, nullable=False)
    items = Column(Text, nullable=False)
    total = Column(Integer, nullable=False)


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    confirmation_id = Column(String, nullable=False)
    items = Column(Text, nullable=False)
    total = Column(Integer, nullable=False)
    status = Column(String, default="PLACED")
    created_at = Column(DateTime, default=datetime.utcnow)


Base.metadata.create_all(bind=engine)


# ==================================================
# REQUEST MODEL
# ==================================================

class PlaceOrderRequest(BaseModel):
    confirmation_id: str


# ==================================================
# VALIDATION HELPERS
# ==================================================

def validate_order_cart(user, items):

    from main import dishes

    for item in items:

        dish = next(
            (d for d in dishes if d["id"] == item.dish_id),
            None
        )

        if not dish:
            raise HTTPException(
                status_code=400,
                detail=f"Dish {item.dish_id} is no longer available."
            )

        validate_diet(user, dish)
        validate_allergens(user, dish)


def get_order_items(items):

    result = [
        {
            "dish_id": item.dish_id,
            "dish_name": item.dish_name,
            "price": item.price,
            "quantity": item.quantity
        }
        for item in items
    ]

    return sorted(result, key=lambda x: x["dish_id"])


def calculate_total(items):

    return sum(
        item.price * item.quantity
        for item in items
    )


def check_order_limit(total):

    if total > 2000:
        raise HTTPException(
            status_code=400,
            detail="Order exceeds ₹2000. Please reduce your cart."
        )


# ==================================================
# PREVIEW ORDER
# ==================================================

@router.post("/preview")
def preview_order(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    items = db.query(CartItem).filter(
        CartItem.user_id == user.id
    ).all()

    if not items:
        raise HTTPException(
            status_code=400,
            detail="Cart is empty."
        )

    validate_order_cart(user, items)

    total = calculate_total(items)
    check_order_limit(total)

    confirmation_id = secrets.token_urlsafe(32)

    order_items = get_order_items(items)

    confirmation = OrderConfirmation(
        user_id=user.id,
        confirmation_id=confirmation_id,
        expires_at=datetime.utcnow() + timedelta(minutes=10),
        used=0
    )

    snapshot = OrderConfirmationSnapshot(
        confirmation_id=confirmation_id,
        items=json.dumps(order_items),
        total=total
    )

    try:
        db.add(confirmation)
        db.add(snapshot)
        db.commit()

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to create order preview."
        )

    return {
        "message": "Please confirm your order.",
        "confirmation_id": confirmation_id,
        "items": order_items,
        "total": total,
        "expires_in_minutes": 10
    }


# ==================================================
# PLACE ORDER
# ==================================================

@router.post("/place")
def place_order(
    data: PlaceOrderRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    confirmation = db.query(OrderConfirmation).filter(
        OrderConfirmation.confirmation_id == data.confirmation_id,
        OrderConfirmation.user_id == user.id
    ).first()

    if not confirmation:
        raise HTTPException(
            status_code=400,
            detail="Invalid confirmation ID."
        )

    if confirmation.used:
        raise HTTPException(
            status_code=400,
            detail="Confirmation already used."
        )

    if datetime.utcnow() >= confirmation.expires_at:
        raise HTTPException(
            status_code=400,
            detail="Confirmation expired. Please preview your order again."
        )

    snapshot = db.query(OrderConfirmationSnapshot).filter(
        OrderConfirmationSnapshot.confirmation_id == data.confirmation_id
    ).first()

    if not snapshot:
        raise HTTPException(
            status_code=400,
            detail="Order preview not found. Please preview again."
        )

    items = db.query(CartItem).filter(
        CartItem.user_id == user.id
    ).all()

    if not items:
        raise HTTPException(
            status_code=400,
            detail="Cart is empty."
        )

    validate_order_cart(user, items)

    current_items = get_order_items(items)
    current_total = calculate_total(items)

    check_order_limit(current_total)

    # Ensure the cart has not changed since preview.
    previewed_items = json.loads(snapshot.items)

    if (
        current_items != previewed_items
        or current_total != snapshot.total
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                "Your cart changed after preview. "
                "Please preview your order again."
            )
        )

    try:

        # Atomically consume the confirmation.
        # Only one request can successfully change used from 0 to 1.
        result = db.execute(
            update(OrderConfirmation)
            .where(
                OrderConfirmation.confirmation_id == data.confirmation_id,
                OrderConfirmation.user_id == user.id,
                OrderConfirmation.used == 0,
                OrderConfirmation.expires_at > datetime.utcnow()
            )
            .values(used=1)
        )

        if result.rowcount != 1:
            db.rollback()
            raise HTTPException(
                status_code=400,
                detail="Confirmation already used or expired."
            )

        order = Order(
            user_id=user.id,
            confirmation_id=data.confirmation_id,
            items=json.dumps(current_items),
            total=current_total,
            status="PLACED"
        )

        db.add(order)

        for item in items:
            db.delete(item)

        db.commit()
        db.refresh(order)

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to place order. Please try again."
        )

    return {
        "message": "Order placed successfully.",
        "order_id": order.id,
        "status": order.status,
        "total": order.total
    }


# ==================================================
# ORDER HISTORY
# Keep this ABOVE /{order_id}
# ==================================================

@router.get("/history")
def get_order_history(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    orders = db.query(Order).filter(
        Order.user_id == user.id
    ).order_by(
        Order.created_at.desc()
    ).all()

    return {
        "orders": [
            {
                "order_id": order.id,
                "items": json.loads(order.items),
                "total": order.total,
                "status": order.status,
                "created_at": order.created_at
            }
            for order in orders
        ],
        "count": len(orders)
    }


# ==================================================
# TRACK ORDER
# ==================================================

@router.get("/{order_id}")
def track_order(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == user.id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found."
        )

    return {
        "order_id": order.id,
        "items": json.loads(order.items),
        "total": order.total,
        "status": order.status,
        "created_at": order.created_at
    }


# ==================================================
# CANCEL ORDER
# ==================================================

@router.post("/{order_id}/cancel")
def cancel_order(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    try:

        result = db.execute(
            update(Order)
            .where(
                Order.id == order_id,
                Order.user_id == user.id,
                Order.status == "PLACED"
            )
            .values(status="CANCELLED")
        )

        if result.rowcount != 1:

            db.rollback()

            order = db.query(Order).filter(
                Order.id == order_id,
                Order.user_id == user.id
            ).first()

            if not order:
                raise HTTPException(
                    status_code=404,
                    detail="Order not found."
                )

            raise HTTPException(
                status_code=400,
                detail="Only placed orders can be cancelled."
            )

        db.commit()

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to cancel order."
        )

    return {
        "message": "Order cancelled successfully.",
        "order_id": order_id,
        "status": "CANCELLED"
    }


# ==================================================
# ORDER STATUS SIMULATOR
# ==================================================

@router.post("/{order_id}/simulate")
def simulate_order_status(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == user.id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found."
        )

    if order.status == "CANCELLED":
        raise HTTPException(
            status_code=400,
            detail="Cancelled orders cannot be updated."
        )

    if order.status == "DELIVERED":
        return {
            "message": "Order already delivered.",
            "status": "DELIVERED"
        }

    statuses = [
        "PLACED",
        "ACCEPTED",
        "PREPARING",
        "OUT_FOR_DELIVERY",
        "DELIVERED"
    ]

    if order.status not in statuses:
        raise HTTPException(
            status_code=400,
            detail="Invalid order status."
        )

    current_index = statuses.index(order.status)
    next_status = statuses[current_index + 1]

    try:

        # Update only if the order still has its previous status.
        result = db.execute(
            update(Order)
            .where(
                Order.id == order_id,
                Order.user_id == user.id,
                Order.status == order.status
            )
            .values(status=next_status)
        )

        if result.rowcount != 1:
            db.rollback()
            raise HTTPException(
                status_code=409,
                detail="Order status changed. Please refresh and try again."
            )

        db.commit()

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to update order status."
        )

    return {
        "message": "Order status updated.",
        "order_id": order_id,
        "status": next_status
    }
