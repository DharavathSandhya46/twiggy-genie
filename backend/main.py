
from fastapi import FastAPI, HTTPException
from pathlib import Path
from contextlib import asynccontextmanager
import json
import math

from mcp.server.transport_security import TransportSecuritySettings

from auth import router as auth_router
from cart import router as cart_router
from orders import router as orders_router
from mcp_server import mcp


# --------------------------------------------------
# MCP APPLICATION AND RENDER HOST SECURITY
# --------------------------------------------------

mcp_app = mcp.streamable_http_app(
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[
            "twiggy-genie-backend-tfg0.onrender.com",
            "127.0.0.1:*",
            "localhost:*"
        ]
    )
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp.session_manager.run():
        yield


# --------------------------------------------------
# FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="Twiggy Genie",
    description="AI Powered Food Ordering Platform",
    version="1.0.0",
    lifespan=lifespan,
    redirect_slashes=False
)


# --------------------------------------------------
# CONNECT API ROUTERS
# --------------------------------------------------

app.include_router(auth_router)
app.include_router(cart_router)
app.include_router(orders_router)


# --------------------------------------------------
# LOAD RESTAURANT DATASET
# --------------------------------------------------

DATA_FILE = Path(__file__).parent / "data" / "restaurants.json"

with open(DATA_FILE, "r", encoding="utf-8") as file:
    restaurants = json.load(file)


# --------------------------------------------------
# LOAD DISH DATASET
# --------------------------------------------------

DISHES_FILE = Path(__file__).parent / "data" / "dishes.json"

with open(DISHES_FILE, "r", encoding="utf-8") as file:
    dishes = json.load(file)


# --------------------------------------------------
# CALCULATE DISTANCE USING HAVERSINE FORMULA
# --------------------------------------------------

def calculate_distance(lat1, lon1, lat2, lon2):

    earth_radius = 6371

    lat1 = math.radians(lat1)
    lon1 = math.radians(lon1)
    lat2 = math.radians(lat2)
    lon2 = math.radians(lon2)

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return earth_radius * c


# --------------------------------------------------
# ESTIMATE DELIVERY TIME
# --------------------------------------------------

def calculate_delivery_eta(distance, prep_minutes):

    travel_minutes = (distance / 25) * 60
    eta = prep_minutes + travel_minutes + 5

    return round(eta)


# --------------------------------------------------
# HOME API
# --------------------------------------------------

@app.get("/")
def home():

    return {
        "message": "Welcome to Twiggy Genie!",
        "status": "Running"
    }


# --------------------------------------------------
# HEALTH API
# --------------------------------------------------

@app.get("/health")
def health():

    return {
        "status": "healthy"
    }


# --------------------------------------------------
# SEARCH RESTAURANTS
# --------------------------------------------------

@app.get("/restaurants")
def get_restaurants(
    city: str = None,
    cuisine: str = None,
    min_rating: float = None,
    open_only: bool = None,
    price_band: int = None,
    veg_type: str = None,
    max_price: float = None,
    max_prep_minutes: int = None,
    min_dish_rating: float = None,
    user_lat: float = None,
    user_lng: float = None,
    max_eta: int = None
):

    if (user_lat is None) != (user_lng is None):
        raise HTTPException(
            status_code=400,
            detail="Please provide both user_lat and user_lng"
        )

    result = []

    for restaurant in restaurants:

        if city and restaurant["city"].lower() != city.lower():
            continue

        if cuisine and cuisine.lower() not in restaurant["cuisine"].lower():
            continue

        if min_rating is not None and restaurant["rating"] < min_rating:
            continue

        if open_only is not None and restaurant["is_open"] != open_only:
            continue

        if price_band is not None and restaurant["price_band"] > price_band:
            continue

        restaurant_dishes = [
            d for d in dishes
            if d["restaurant_id"] == restaurant["id"]
        ]

        if veg_type:
            restaurant_dishes = [
                d for d in restaurant_dishes
                if d["veg_type"].lower() == veg_type.lower()
            ]

        if max_price is not None:
            restaurant_dishes = [
                d for d in restaurant_dishes
                if d["price"] <= max_price
            ]

        if max_prep_minutes is not None:
            restaurant_dishes = [
                d for d in restaurant_dishes
                if d["prep_minutes"] <= max_prep_minutes
            ]

        if min_dish_rating is not None:
            restaurant_dishes = [
                d for d in restaurant_dishes
                if d["rating"] >= min_dish_rating
            ]

        if not restaurant_dishes:
            if any([
                veg_type,
                max_price is not None,
                max_prep_minutes is not None,
                min_dish_rating is not None
            ]):
                continue

        restaurant_data = restaurant.copy()
        restaurant_data["matching_dishes_count"] = len(restaurant_dishes)

        if user_lat is not None and user_lng is not None:

            distance = calculate_distance(
                user_lat,
                user_lng,
                restaurant["lat"],
                restaurant["lng"]
            )

            restaurant_data["distance_km"] = round(distance, 2)

            prep_time = (
                min(d["prep_minutes"] for d in restaurant_dishes)
                if restaurant_dishes else 0
            )

            eta = calculate_delivery_eta(distance, prep_time)
            restaurant_data["delivery_eta_minutes"] = eta

            if max_eta is not None and eta > max_eta:
                continue

        result.append(restaurant_data)

    return {
        "total": len(result),
        "restaurants": result
    }


# --------------------------------------------------
# GET RESTAURANT BY ID
# --------------------------------------------------

@app.get("/restaurants/{restaurant_id}")
def get_restaurant(restaurant_id: str):

    for restaurant in restaurants:
        if restaurant["id"] == restaurant_id:
            return restaurant

    raise HTTPException(
        status_code=404,
        detail="Restaurant not found"
    )


# --------------------------------------------------
# GET RESTAURANT MENU
# --------------------------------------------------

@app.get("/restaurants/{restaurant_id}/menu")
def get_menu(
    restaurant_id: str,
    veg_type: str = None,
    max_price: float = None,
    jain_friendly: bool = None,
    max_prep_minutes: int = None,
    min_rating: float = None
):

    restaurant_exists = any(
        r["id"] == restaurant_id for r in restaurants
    )

    if not restaurant_exists:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    result = [
        d for d in dishes
        if d["restaurant_id"] == restaurant_id
    ]

    if veg_type:
        result = [
            d for d in result
            if d["veg_type"].lower() == veg_type.lower()
        ]

    if max_price is not None:
        result = [
            d for d in result
            if d["price"] <= max_price
        ]

    if jain_friendly is not None:
        result = [
            d for d in result
            if d["jain_friendly"] == jain_friendly
        ]

    if max_prep_minutes is not None:
        result = [
            d for d in result
            if d["prep_minutes"] <= max_prep_minutes
        ]

    if min_rating is not None:
        result = [
            d for d in result
            if d["rating"] >= min_rating
        ]

    return {
        "restaurant_id": restaurant_id,
        "total_dishes": len(result),
        "menu": result
    }


# --------------------------------------------------
# MOUNT MCP SERVER
# --------------------------------------------------

app.mount("/", mcp_app)
