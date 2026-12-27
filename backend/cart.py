
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from typing import Optional
from auth import Base, engine, get_db, get_current_user, User
import json

router = APIRouter(prefix="/api/cart", tags=["Cart"])


# =====================================================
# DATABASE MODEL
# =====================================================

class CartItem(Base):
    __tablename__ = "cart_items"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    dish_id = Column(String, nullable=False)
    dish_name = Column(String, nullable=False)
    price = Column(Integer, nullable=False)
    quantity = Column(Integer, default=1)


Base.metadata.create_all(bind=engine)


# =====================================================
# REQUEST MODELS
# =====================================================

class AddCartRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=10)


class RemoveCartRequest(BaseModel):
    dish_id: str
    quantity: Optional[int] = Field(default=None, ge=1, le=10)


# =====================================================
# INVALIDATE OLD ORDER CONFIRMATIONS
# =====================================================

def invalidate_pending_confirmations(db: Session, user_id: int):

    from orders import OrderConfirmation

    confirmations = db.query(OrderConfirmation).filter(
        OrderConfirmation.user_id == user_id,
        OrderConfirmation.used == False
    ).all()

    for confirmation in confirmations:
        confirmation.used = True

    db.flush()


# =====================================================
# ALLERGEN NORMALIZATION
# =====================================================

def normalize_allergen(value):

    value = str(value).strip().lower()

    aliases = {
        "peanuts": "peanut",
        "tree nuts": "tree_nut",
        "tree nut": "tree_nut",
        "tree_nuts": "tree_nut",
        "milk": "dairy"
    }

    return aliases.get(value, value)


# =====================================================
# SAFETY HELPERS
# =====================================================

def get_user_allergens(user):

    try:
        allergens = json.loads(user.allergens or "[]")

        if not isinstance(allergens, list):
            raise ValueError("Allergen profile must be a list.")

        return {
            normalize_allergen(a)
            for a in allergens
            if isinstance(a, str) and a.strip()
        }

    except (TypeError, json.JSONDecodeError, ValueError):

        raise HTTPException(
            status_code=400,
            detail="Invalid allergen profile. Please update your profile."
        )


def validate_diet(user, dish):

    diet = (user.diet or "").strip().lower()
    veg_type = (dish.get("veg_type") or "").strip().lower()

    if diet == "veg":

        if veg_type != "veg":
            raise HTTPException(
                status_code=400,
                detail="This dish does not match your vegetarian preference."
            )

    elif diet == "jain":

        if veg_type != "veg" or not dish.get("jain_friendly", False):
            raise HTTPException(
                status_code=400,
                detail="This dish is not Jain-friendly."
            )

    elif diet == "eggetarian":

        if veg_type not in ("veg", "egg"):
            raise HTTPException(
                status_code=400,
                detail="This dish does not match your eggetarian preference."
            )

    elif diet == "nonveg":

        if veg_type not in ("veg", "egg", "nonveg"):
            raise HTTPException(
                status_code=400,
                detail="Invalid dish category."
            )

    else:

        raise HTTPException(
            status_code=400,
            detail="Invalid diet preference. Please update your profile."
        )


def validate_allergens(user, dish):

    user_allergens = get_user_allergens(user)
    raw_dish_allergens = dish.get("allergens", [])

    if not isinstance(raw_dish_allergens, list):

        raise HTTPException(
            status_code=400,
            detail="Invalid dish allergen information."
        )

    dish_allergens = {
        normalize_allergen(a)
        for a in raw_dish_allergens
        if isinstance(a, str) and a.strip()
    }

    unsafe_allergens = user_allergens.intersection(dish_allergens)

    if unsafe_allergens:

        raise HTTPException(
            status_code=400,
            detail=(
                "Dish contains your restricted allergen(s): "
                + ", ".join(sorted(unsafe_allergens))
            )
        )


# =====================================================
# MIXED-RESTAURANT CART PROTECTION
# =====================================================

def validate_same_restaurant(db, user, new_dish, dishes):

    existing_items = db.query(CartItem).filter(
        CartItem.user_id == user.id
    ).all()

    for existing_item in existing_items:

        existing_dish = next(
            (
                d for d in dishes
                if d["id"] == existing_item.dish_id
            ),
            None
        )

        if not existing_dish:

            raise HTTPException(
                status_code=400,
                detail=(
                    "Your cart contains an invalid dish. "
                    "Please clear your cart."
                )
            )

        if (
            existing_dish["restaurant_id"]
            != new_dish["restaurant_id"]
        ):

            raise HTTPException(
                status_code=400,
                detail=(
                    "You can order from only one restaurant at a time. "
                    "Please clear your cart before adding dishes "
                    "from another restaurant."
                )
            )


# =====================================================
# ADD TO CART
# =====================================================

@router.post("/add")
def add_to_cart(
    data: AddCartRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    from main import dishes

    dish = next(
        (d for d in dishes if d["id"] == data.dish_id),
        None
    )

    if not dish:

        raise HTTPException(
            status_code=404,
            detail="Dish not found."
        )

    # Check that every item belongs to the same restaurant
    validate_same_restaurant(
        db,
        user,
        dish,
        dishes
    )

    # Validate diet and allergens
    validate_diet(user, dish)
    validate_allergens(user, dish)

    item = db.query(CartItem).filter(
        CartItem.user_id == user.id,
        CartItem.dish_id == data.dish_id
    ).first()

    if item:

        if item.quantity + data.quantity > 10:

            raise HTTPException(
                status_code=400,
                detail="Maximum quantity of 10 per dish exceeded."
            )

        item.quantity += data.quantity

    else:

        item = CartItem(
            user_id=user.id,
            dish_id=dish["id"],
            dish_name=dish["name"],
            price=dish["price"],
            quantity=data.quantity
        )

        db.add(item)

    try:

        invalidate_pending_confirmations(db, user.id)
        db.commit()

    except Exception:

        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to add dish to cart."
        )

    return {
        "message": "Safe dish added to cart successfully.",
        "dish_id": dish["id"],
        "dish_name": dish["name"],
        "quantity_added": data.quantity
    }


# =====================================================
# REMOVE FROM CART
# =====================================================

@router.delete("/remove")
def remove_from_cart(
    data: RemoveCartRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    item = db.query(CartItem).filter(
        CartItem.user_id == user.id,
        CartItem.dish_id == data.dish_id
    ).first()

    if not item:

        raise HTTPException(
            status_code=404,
            detail="Dish not found in your cart."
        )

    if data.quantity is None or data.quantity >= item.quantity:

        db.delete(item)
        message = "Dish removed from cart successfully."

    else:

        item.quantity -= data.quantity
        message = "Dish quantity reduced successfully."

    try:

        invalidate_pending_confirmations(db, user.id)
        db.commit()

    except Exception:

        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to remove dish from cart."
        )

    return {
        "message": message,
        "dish_id": data.dish_id
    }


# =====================================================
# VIEW CART
# =====================================================

@router.get("/")
def view_cart(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    items = db.query(CartItem).filter(
        CartItem.user_id == user.id
    ).all()

    total = sum(
        item.price * item.quantity
        for item in items
    )

    return {
        "user_id": user.id,
        "items": [
            {
                "dish_id": item.dish_id,
                "dish_name": item.dish_name,
                "price": item.price,
                "quantity": item.quantity
            }
            for item in items
        ],
        "total": total
    }
