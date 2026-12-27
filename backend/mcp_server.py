
import json
import secrets
from datetime import datetime, timedelta
from typing import Optional

from pydantic import AnyHttpUrl

from mcp.server.mcpserver import MCPServer
from mcp.server.auth.provider import TokenVerifier, AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.auth.middleware.auth_context import get_access_token

from auth import SessionLocal, User
from cart import CartItem
from orders import Order, OrderConfirmation


# =====================================================
# ALLERGEN NORMALIZATION
# =====================================================

def normalize_allergen(value):

    value = str(value).strip().lower().replace("_", " ").replace("-", " ")

    aliases = {
        "peanuts": "peanut",
        "groundnut": "peanut",
        "groundnuts": "peanut",
        "tree nuts": "tree nut",
        "almonds": "almond",
        "walnuts": "walnut",
        "cashews": "cashew",
        "hazelnuts": "hazelnut",
        "pistachios": "pistachio",
        "eggs": "egg",
        "dairy": "milk",
        "milk products": "milk",
        "soybeans": "soy",
        "soya": "soy",
        "gluten": "wheat",
    }

    return aliases.get(value, value)


def parse_allergens(value, source_name):

    if value is None or value == "":
        return set()

    if isinstance(value, str):

        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            raise ValueError(
                f"Invalid allergen data for {source_name}."
            )

    if not isinstance(value, (list, tuple, set)):
        raise ValueError(
            f"Allergen data for {source_name} must be a list."
        )

    return {
        normalize_allergen(item)
        for item in value
        if str(item).strip()
    }


# =====================================================
# AUTHENTICATION
# =====================================================

class TwiggyTokenVerifier(TokenVerifier):

    async def verify_token(self, token: str) -> Optional[AccessToken]:

        db = SessionLocal()

        try:

            user = db.query(User).filter(
                User.token == token
            ).first()

            if not user:
                return None

            return AccessToken(
                token=token,
                client_id="twiggy-genie",
                scopes=["user"],
                resource="http://127.0.0.1:8000/mcp",
                subject=str(user.id),
                claims={"user_id": user.id}
            )

        finally:
            db.close()


def get_user_id():

    access_token = get_access_token()

    if not access_token:
        raise ValueError("Authentication required")

    return int(access_token.claims["user_id"])


def get_db():
    return SessionLocal()


# =====================================================
# INVALIDATE OLD CONFIRMATIONS
# =====================================================

def invalidate_pending_confirmations(db, user_id):

    db.query(OrderConfirmation).filter(
        OrderConfirmation.user_id == user_id,
        OrderConfirmation.used == 0
    ).update(
        {OrderConfirmation.used: 1},
        synchronize_session=False
    )


# =====================================================
# MCP SERVER
# =====================================================

mcp = MCPServer(
    name="Twiggy Genie",
    version="1.0.0",
    description="AI-powered food ordering platform",
    token_verifier=TwiggyTokenVerifier(),
    auth=AuthSettings(
        issuer_url=AnyHttpUrl("http://127.0.0.1:8000"),
        resource_server_url=AnyHttpUrl("http://127.0.0.1:8000/mcp"),
        required_scopes=["user"],
        validate_token_resource=False
    )
)


# =====================================================
# TOOL 1: SEARCH RESTAURANTS
# =====================================================

@mcp.tool()
async def search_restaurants(
    city: str = "Hyderabad",
    cuisine: str = "",
    min_rating: float = 0,
    veg_only: bool = False
) -> str:

    from main import restaurants, dishes

    results = []

    for restaurant in restaurants:

        if restaurant["city"].lower() != city.lower():
            continue

        if cuisine and cuisine.lower() not in restaurant["cuisine"].lower():
            continue

        if restaurant["rating"] < min_rating:
            continue

        if veg_only:

            restaurant_dishes = [
                dish for dish in dishes
                if str(dish["restaurant_id"]) == str(restaurant["id"])
            ]

            all_vegetarian = (
                bool(restaurant_dishes)
                and all(
                    str(dish.get("veg_type", "")).strip().lower() == "veg"
                    for dish in restaurant_dishes
                )
            )

            if not all_vegetarian:
                continue

        results.append(restaurant)

    return json.dumps(results, default=str)


# =====================================================
# TOOL 2: GET MENU
# =====================================================

@mcp.tool()
async def get_menu(restaurant_id: str) -> str:

    from main import dishes

    results = [
        dish for dish in dishes
        if str(dish["restaurant_id"]) == str(restaurant_id)
    ]

    user_id = get_user_id()
    db = get_db()

    try:

        user = db.query(User).filter(
            User.id == user_id
        ).first()

        if not user:
            return "User not found."

        diet = (user.diet or "").strip().lower()

        if diet == "veg":

            results = [
                dish for dish in results
                if (dish.get("veg_type") or "").strip().lower() == "veg"
            ]

        elif diet == "jain":

            results = [
                dish for dish in results
                if (dish.get("veg_type") or "").strip().lower() == "veg"
                and dish.get("jain_friendly", False)
            ]

        elif diet == "eggetarian":

            results = [
                dish for dish in results
                if (dish.get("veg_type") or "").strip().lower() in ("veg", "egg")
            ]

        elif diet != "nonveg":
            return "Invalid diet preference."

        return json.dumps(results, default=str)

    finally:
        db.close()


# =====================================================
# TOOL 3: ADD TO CART
# =====================================================

@mcp.tool()
async def add_to_cart(
    dish_id: str,
    quantity: int = 1
) -> str:

    if quantity < 1 or quantity > 10:
        return "Quantity must be between 1 and 10."

    user_id = get_user_id()
    db = get_db()

    try:

        from main import dishes

        dish = next(
            (d for d in dishes if str(d["id"]) == str(dish_id)),
            None
        )

        if not dish:
            return "Dish not found."

        user = db.query(User).filter(
            User.id == user_id
        ).first()

        if not user:
            return "User not found."

        # DIET VALIDATION

        diet = (user.diet or "").strip().lower()
        veg_type = (dish.get("veg_type") or "").strip().lower()

        if diet == "veg" and veg_type != "veg":
            return "Rejected: This dish is not vegetarian."

        if diet == "jain" and (
            veg_type != "veg" or not dish.get("jain_friendly", False)
        ):
            return "Rejected: This dish is not Jain-friendly."

        if diet == "eggetarian" and veg_type not in ("veg", "egg"):
            return "Rejected: This dish does not match your diet."

        if diet not in ("veg", "jain", "eggetarian", "nonveg"):
            return "Rejected: Invalid diet preference."

        # ALLERGEN VALIDATION

        try:

            user_allergens = parse_allergens(
                user.allergens,
                "user profile"
            )

            dish_allergens = parse_allergens(
                dish.get("allergens"),
                "dish menu"
            )

        except ValueError as error:

            print("ALLERGEN DATA ERROR:", error)

            return (
                "Rejected: Unable to verify allergen information. "
                "Please contact support."
            )

        unsafe = user_allergens.intersection(dish_allergens)

        if unsafe:

            return (
                "Rejected: Dish contains restricted allergens: "
                + ", ".join(sorted(unsafe))
            )

        # ADD TO CART

        item = db.query(CartItem).filter(
            CartItem.user_id == user_id,
            CartItem.dish_id == dish_id
        ).first()

        if item:

            if item.quantity + quantity > 10:
                return "Maximum quantity of 10 per dish exceeded."

            item.quantity += quantity

        else:

            item = CartItem(
                user_id=user_id,
                dish_id=dish_id,
                dish_name=dish["name"],
                price=dish["price"],
                quantity=quantity
            )

            db.add(item)

        invalidate_pending_confirmations(db, user_id)

        db.commit()

        return (
            f"Successfully added {quantity} x "
            f"{dish['name']} to your cart."
        )

    except Exception as error:

        db.rollback()
        print("ADD TO CART ERROR:", str(error))

        return "Unable to add item due to a server error."

    finally:
        db.close()


# =====================================================
# TOOL 4: REMOVE FROM CART
# =====================================================

@mcp.tool()
async def remove_from_cart(
    dish_id: str,
    quantity: Optional[int] = None
) -> str:

    if quantity is not None and quantity < 1:
        return "Quantity must be greater than zero."

    user_id = get_user_id()
    db = get_db()

    try:

        item = db.query(CartItem).filter(
            CartItem.user_id == user_id,
            CartItem.dish_id == dish_id
        ).first()

        if not item:
            return "That dish is not in your cart."

        dish_name = item.dish_name
        old_quantity = item.quantity

        if quantity is None or quantity >= old_quantity:

            db.delete(item)
            removed_quantity = old_quantity

        else:

            item.quantity -= quantity
            removed_quantity = quantity

        invalidate_pending_confirmations(db, user_id)

        db.commit()

        return (
            f"Successfully removed {removed_quantity} x "
            f"{dish_name} from your cart."
        )

    except Exception as error:

        db.rollback()
        return f"Unable to remove item: {str(error)}"

    finally:
        db.close()


# =====================================================
# TOOL 5: VIEW CART
# =====================================================

@mcp.tool()
async def view_cart() -> str:

    user_id = get_user_id()
    db = get_db()

    try:

        items = db.query(CartItem).filter(
            CartItem.user_id == user_id
        ).all()

        total = sum(
            item.price * item.quantity
            for item in items
        )

        result = {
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

        return json.dumps(result)

    finally:
        db.close()


# =====================================================
# TOOL 6: PREVIEW ORDER
# =====================================================

@mcp.tool()
async def preview_order() -> str:

    user_id = get_user_id()
    db = get_db()

    try:

        items = db.query(CartItem).filter(
            CartItem.user_id == user_id
        ).all()

        if not items:
            return "Cart is empty."

        total = sum(
            item.price * item.quantity
            for item in items
        )

        invalidate_pending_confirmations(db, user_id)

        confirmation_id = secrets.token_urlsafe(16)

        confirmation = OrderConfirmation(
            user_id=user_id,
            confirmation_id=confirmation_id,
            expires_at=datetime.utcnow() + timedelta(minutes=10),
            used=0
        )

        db.add(confirmation)
        db.commit()

        result = {
            "message": "Please review your order and confirm before placing it.",
            "confirmation_id": confirmation_id,
            "items": [
                {
                    "dish_id": item.dish_id,
                    "dish_name": item.dish_name,
                    "price": item.price,
                    "quantity": item.quantity
                }
                for item in items
            ],
            "total": total,
            "high_value_order": total > 2000,
            "requires_additional_confirmation": total > 2000,
            "expires_in_minutes": 10
        }

        return json.dumps(result)

    except Exception as error:

        db.rollback()
        print("PREVIEW ORDER ERROR:", str(error))

        return f"Unable to preview order: {str(error)}"

    finally:
        db.close()


# =====================================================
# TOOL 7: PLACE ORDER
# =====================================================

@mcp.tool()
async def place_order(
    confirmation_id: str,
    high_value_confirmed: bool = False
) -> str:

    user_id = get_user_id()
    db = get_db()

    try:

        confirmation = db.query(OrderConfirmation).filter(
            OrderConfirmation.confirmation_id == confirmation_id,
            OrderConfirmation.user_id == user_id
        ).first()

        if not confirmation:
            return "Invalid confirmation ID."

        if confirmation.used:
            return "Confirmation already used or invalidated."

        if datetime.utcnow() > confirmation.expires_at:
            return "Confirmation expired. Please preview your order again."

        items = db.query(CartItem).filter(
            CartItem.user_id == user_id
        ).all()

        if not items:
            return "Cart is empty."

        total = sum(
            item.price * item.quantity
            for item in items
        )

        # SERVER-SIDE EXTRA CONFIRMATION

        if total > 2000 and high_value_confirmed is not True:

            return json.dumps({
                "status": "ADDITIONAL_CONFIRMATION_REQUIRED",
                "message": (
                    "This order exceeds ₹2000. "
                    "Please provide additional explicit confirmation "
                    "before placing this order."
                ),
                "total": total,
                "confirmation_id": confirmation_id
            })

        order_items = [
            {
                "dish_id": item.dish_id,
                "dish_name": item.dish_name,
                "price": item.price,
                "quantity": item.quantity
            }
            for item in items
        ]

        order = Order(
            user_id=user_id,
            confirmation_id=confirmation_id,
            items=json.dumps(order_items),
            total=total,
            status="PLACED"
        )

        confirmation.used = 1

        for item in items:
            db.delete(item)

        db.add(order)
        db.commit()
        db.refresh(order)

        return json.dumps({
            "message": "Order placed successfully.",
            "order_id": order.id,
            "status": order.status,
            "total": order.total
        })

    except Exception as error:

        db.rollback()
        print("PLACE ORDER ERROR:", str(error))

        return f"Unable to place order: {str(error)}"

    finally:
        db.close()


# =====================================================
# TOOL 8: TRACK ORDER
# =====================================================

@mcp.tool()
async def track_order(order_id: int) -> str:

    user_id = get_user_id()
    db = get_db()

    try:

        order = db.query(Order).filter(
            Order.id == order_id,
            Order.user_id == user_id
        ).first()

        if not order:
            return "Order not found."

        result = {
            "order_id": order.id,
            "items": json.loads(order.items),
            "total": order.total,
            "status": order.status,
            "created_at": str(order.created_at)
        }

        return json.dumps(result)

    except Exception as error:

        print("TRACK ORDER ERROR:", str(error))
        return "Unable to retrieve order details."

    finally:
        db.close()


# =====================================================
# TOOL 9: CANCEL ORDER
# =====================================================

@mcp.tool()
async def cancel_order(order_id: int) -> str:

    user_id = get_user_id()
    db = get_db()

    try:

        order = db.query(Order).filter(
            Order.id == order_id,
            Order.user_id == user_id
        ).first()

        if not order:
            return "Order not found."

        if order.status != "PLACED":
            return "Only placed orders can be cancelled."

        order.status = "CANCELLED"

        db.commit()

        return json.dumps({
            "message": "Order cancelled successfully.",
            "order_id": order.id,
            "status": order.status
        })

    except Exception as error:

        db.rollback()
        return f"Unable to cancel order: {str(error)}"

    finally:
        db.close()


# =====================================================
# TOOL 10: GET ORDER HISTORY
# =====================================================

@mcp.tool()
async def get_order_history() -> str:

    user_id = get_user_id()
    db = get_db()

    try:

        orders = db.query(Order).filter(
            Order.user_id == user_id
        ).order_by(
            Order.created_at.desc()
        ).all()

        if not orders:
            return "You have not placed any orders yet."

        result = []

        for order in orders:

            result.append({
                "order_id": order.id,
                "items": json.loads(order.items),
                "total": order.total,
                "status": order.status,
                "created_at": str(order.created_at)
            })

        return json.dumps(result, default=str)

    except Exception as error:

        print("ORDER HISTORY ERROR:", str(error))
        return "Unable to retrieve your order history."

    finally:
        db.close()
