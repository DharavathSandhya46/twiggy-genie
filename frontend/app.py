
import os
import re
import json
import asyncio
import traceback
import urllib.request
import urllib.error

import streamlit as st
import httpx2

from google import genai
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


# =====================================================
# PAGE SETTINGS
# =====================================================

st.set_page_config(
    page_title="Twiggy Genie",
    page_icon="🍔",
    layout="wide"
)

BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
API_URL = BACKEND_URL
MCP_URL = f"{BACKEND_URL}/mcp"
GEMINI_MODEL = "gemini-3.5-flash-lite"


# =====================================================
# SESSION INITIALIZATION
# =====================================================

defaults = {
    "auth_token": None,
    "authenticated": False,
    "restaurants": [],
    "menu": [],
    "selected_restaurant": None,
    "restaurant_search_key": None,
    "cart_data": None,
    "confirmation_id": None,
    "order_result": None,
    "order_preview": None,
    "order_history": None,
    "tracking_results": {},
    "simulation_results": {},
    "pending_cancel_order_id": None,
    "pending_dish_choices": [],
    "pending_dish_quantity": 1,
    "tool_trace": [],
    "current_user_message": "",
    "messages": [
        {
            "role": "assistant",
            "content": (
                "Welcome to Twiggy Genie! 🍔\n\n"
                "I can help you find restaurants, explore menus "
                "and manage your food cart.\n\n"
                "What would you like to eat today?"
            )
        }
    ]
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


# =====================================================
# API HELPERS
# =====================================================

def api_request(path, method="GET", body=None, token=None):

    if token is None:
        token = st.session_state.get("auth_token")

    headers = {"Accept": "application/json"}

    if token:
        headers["Authorization"] = f"Bearer {token}"

    data = None

    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode("utf-8")

    request = urllib.request.Request(
        f"{API_URL}{path}",
        data=data,
        headers=headers,
        method=method
    )

    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            raw = response.read().decode("utf-8")

            if not raw:
                return {}, None

            try:
                return json.loads(raw), None
            except json.JSONDecodeError:
                return raw, None

    except urllib.error.HTTPError as error:
        error_body = error.read().decode("utf-8")
        return None, f"API Error {error.code}: {error_body}"

    except Exception as error:
        return None, str(error)


# =====================================================
# SESSION RESET
# =====================================================

def clear_user_session():

    keys = [
        "restaurants",
        "menu",
        "selected_restaurant",
        "restaurant_search_key",
        "cart_data",
        "confirmation_id",
        "order_result",
        "order_preview",
        "order_history",
        "tracking_results",
        "simulation_results",
        "pending_cancel_order_id",
        "pending_dish_choices",
        "pending_dish_quantity",
        "tool_trace",
        "current_user_message",
        "messages",
        "restaurant_selector_widget"
    ]

    for key in keys:
        if key in st.session_state:
            del st.session_state[key]

    st.session_state.auth_token = None
    st.session_state.authenticated = False


# =====================================================
# AUTHENTICATION
# =====================================================

def show_authentication():

    st.title("🍔 Twiggy Genie")
    st.caption("Your AI-powered food ordering assistant")

    st.divider()

    login_tab, signup_tab = st.tabs(
        ["🔐 Login", "📝 Sign Up"]
    )

    with login_tab:

        with st.form("login_form"):

            st.subheader("Login to your account")

            email = st.text_input("Email address")

            password = st.text_input(
                "Password",
                type="password"
            )

            login_button = st.form_submit_button(
                "Login",
                use_container_width=True
            )

        if login_button:

            if not email.strip() or not password:
                st.error("Please enter your email and password.")

            else:

                result, error = api_request(
                    "/api/login",
                    method="POST",
                    body={
                        "email": email.strip(),
                        "password": password
                    },
                    token=""
                )

                if error:
                    st.error(error)

                elif isinstance(result, dict) and result.get("token"):

                    clear_user_session()

                    st.session_state.auth_token = result["token"]
                    st.session_state.authenticated = True

                    st.success("Login successful!")
                    st.rerun()

                else:
                    st.error("Login failed. Please try again.")

    with signup_tab:

        with st.form("signup_form"):

            st.subheader("Create a new account")

            name = st.text_input("Full name")

            email = st.text_input(
                "Email address",
                key="signup_email"
            )

            password = st.text_input(
                "Password",
                type="password",
                key="signup_password"
            )

            address = st.text_input("Delivery address")

            city = st.text_input(
                "City",
                value="Hyderabad"
            )

            diet = st.selectbox(
                "Diet preference",
                ["veg", "jain", "eggetarian", "nonveg"]
            )

            allergens = st.text_input(
                "Allergens (comma-separated)",
                placeholder="Example: peanuts, milk"
            )

            budget = st.number_input(
                "Default budget (₹)",
                min_value=0,
                value=500,
                step=50
            )

            signup_button = st.form_submit_button(
                "Create Account",
                use_container_width=True
            )

        if signup_button:

            if not all([
                name.strip(),
                email.strip(),
                password,
                city.strip()
            ]):
                st.error("Please fill in all required fields.")

            elif len(password) < 8:
                st.error("Password must contain at least 8 characters.")

            else:

                allergen_list = [
                    item.strip().lower()
                    for item in allergens.split(",")
                    if item.strip()
                ]

                result, error = api_request(
                    "/api/signup",
                    method="POST",
                    body={
                        "name": name.strip(),
                        "email": email.strip(),
                        "password": password,
                        "address": address.strip(),
                        "city": city.strip(),
                        "diet": diet,
                        "allergens": allergen_list,
                        "budget": int(budget)
                    },
                    token=""
                )

                if error:
                    st.error(error)

                elif isinstance(result, dict) and result.get("token"):

                    clear_user_session()

                    st.session_state.auth_token = result["token"]
                    st.session_state.authenticated = True

                    st.success("Account created successfully!")
                    st.rerun()

                else:
                    st.error("Could not create account. Please try again.")


# =====================================================
# AUTHENTICATION GATE
# =====================================================

if (
    not st.session_state.authenticated
    or not st.session_state.auth_token
):
    show_authentication()
    st.stop()


# =====================================================
# PROFILE
# =====================================================

def get_current_profile():

    token = st.session_state.get("auth_token")

    if not token:
        return None

    data, error = api_request("/api/me", token=token)

    if error or not isinstance(data, dict):
        return None

    return {
        "user_id": data.get("user_id", data.get("id")),
        "name": data.get("name"),
        "email": data.get("email"),
        "city": data.get("city"),
        "diet": data.get("diet"),
        "allergens": data.get("allergens", []),
        "budget": data.get("budget")
    }


profile = get_current_profile()

if profile is None:

    st.error("Your login session is invalid or expired.")

    if st.button("Return to Login"):
        clear_user_session()
        st.rerun()

    st.stop()


# =====================================================
# GEMINI
# =====================================================

def get_gemini_client():

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise ValueError("GEMINI_API_KEY is not configured.")

    return genai.Client(api_key=api_key)


def extract_json(text):

    if not text:
        return None

    text = text.strip()

    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", text, re.DOTALL)

    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            return None

    return None


# =====================================================
# ORDER API HELPERS
# =====================================================

def get_order_history():

    return api_request(
        "/api/orders/history",
        token=st.session_state.get("auth_token")
    )


def track_order(order_id):

    return api_request(
        f"/api/orders/{order_id}",
        token=st.session_state.get("auth_token")
    )


def simulate_next_status(order_id):

    return api_request(
        f"/api/orders/{order_id}/simulate",
        method="POST",
        body={},
        token=st.session_state.get("auth_token")
    )


def extract_orders(data):

    if isinstance(data, dict):
        orders = data.get("orders", [])
    elif isinstance(data, list):
        orders = data
    else:
        orders = []

    if not isinstance(orders, list):
        return []

    return [
        order for order in orders
        if isinstance(order, dict)
    ]


# =====================================================
# MCP CONNECTION
# =====================================================

async def call_mcp_tool(tool_name, arguments=None):

    token = st.session_state.get("auth_token")

    if not token:
        return "ERROR: Please log in again."

    allowed_tools = {
        "search_restaurants",
        "get_menu",
        "add_to_cart",
        "remove_from_cart",
        "view_cart",
        "preview_order",
        "place_order",
        "track_order",
        "cancel_order",
        "get_order_history"
    }

    if tool_name not in allowed_tools:
        return "ERROR: Tool is not allowed."

    headers = {
        "Authorization": f"Bearer {token}"
    }

    try:

        async with httpx2.AsyncClient(
            headers=headers,
            timeout=30.0
        ) as http_client:

            async with streamable_http_client(
                MCP_URL,
                http_client=http_client,
                terminate_on_close=False
            ) as (read_stream, write_stream):

                async with ClientSession(
                    read_stream,
                    write_stream
                ) as session:

                    await session.initialize()

                    result = await session.call_tool(
                        tool_name,
                        arguments=arguments or {}
                    )

                    if result.is_error:
                        return "TOOL ERROR: " + str(result.content)

                    structured = getattr(
                        result,
                        "structuredContent",
                        None
                    )

                    if structured is not None:
                        return json.dumps(
                            structured,
                            ensure_ascii=False,
                            default=str
                        )

                    return "\n".join(
                        item.text
                        for item in result.content
                        if hasattr(item, "text")
                    )

    except Exception:
        return (
            "CONNECTION ERROR:\n"
            + traceback.format_exc()
        )


# =====================================================
# GENERAL HELPERS
# =====================================================

def parse_result(result):

    if isinstance(result, str):
        try:
            return json.loads(result)
        except Exception:
            return None

    return result


def find_confirmation_id(data):

    if isinstance(data, dict):

        for key in ("confirmation_id", "confirmationId"):
            if data.get(key):
                return data[key]

        for value in data.values():
            found = find_confirmation_id(value)
            if found:
                return found

    elif isinstance(data, list):

        for item in data:
            found = find_confirmation_id(item)
            if found:
                return found

    return None


def has_error(response):

    response = str(response)

    return any(
        error in response
        for error in [
            "TOOL ERROR",
            "CONNECTION ERROR",
            "Rejected:",
            "ERROR:"
        ]
    )


def add_tool_trace(tool_name, arguments, result):

    st.session_state.tool_trace.append({
        "tool": tool_name,
        "arguments": arguments,
        "result": str(result)[:1500]
    })

    st.session_state.tool_trace = (
        st.session_state.tool_trace[-20:]
    )


def refresh_cart():

    response = asyncio.run(
        call_mcp_tool("view_cart")
    )

    add_tool_trace("view_cart", {}, response)

    if has_error(response):
        return None, response

    data = parse_result(response)

    if not isinstance(data, dict):
        return None, "Unable to read cart data."

    st.session_state.cart_data = data

    return data, None


def invalidate_order_preview():

    st.session_state.confirmation_id = None
    st.session_state.order_preview = None
    st.session_state.order_result = None


# =====================================================
# RESTAURANT NAME MATCHING
# =====================================================

def normalize_text(value):

    return re.sub(
        r"[^a-z0-9]",
        "",
        str(value).lower()
    )


def find_requested_restaurant(user_message):

    message = normalize_text(user_message)

    matches = []

    for restaurant in st.session_state.restaurants:

        name = restaurant.get("name", "")
        normalized_name = normalize_text(name)

        if normalized_name and normalized_name in message:
            matches.append(restaurant)

    if len(matches) == 1:
        return matches[0]

    return None


def restaurant_selector_label(restaurant):

    return (
        f"{restaurant.get('name', 'Restaurant')} | "
        f"{restaurant.get('cuisine', 'Cuisine not listed')} | "
        f"⭐ {restaurant.get('rating', 'N/A')} "
        f"| {restaurant.get('id')}"
    )


# =====================================================
# SAFE APPLICATION CONTEXT
# =====================================================

def safe_food_context():

    restaurants = []

    for restaurant in st.session_state.restaurants:

        restaurants.append({
            "id": restaurant.get("id"),
            "name": restaurant.get("name"),
            "cuisine": restaurant.get("cuisine"),
            "rating": restaurant.get("rating"),
            "is_open": restaurant.get("is_open"),
            "open_hours": restaurant.get("open_hours")
        })

    menu = []

    for dish in st.session_state.menu:

        menu.append({
            "id": dish.get("id"),
            "name": dish.get("name"),
            "price": dish.get("price"),
            "rating": dish.get("rating"),
            "veg_type": dish.get("veg_type"),
            "prep_minutes": dish.get("prep_minutes"),
            "allergens": dish.get("allergens", [])
        })

    selected = st.session_state.selected_restaurant

    return {
        "user_profile": profile,
        "restaurants": restaurants,
        "menu": menu,
        "cart": st.session_state.cart_data,
        "selected_restaurant": (
            {
                "id": selected.get("id"),
                "name": selected.get("name")
            }
            if selected else None
        )
    }


# =====================================================
# INTENT DETECTION
# =====================================================

def is_new_command(message):

    text = message.lower().strip()

    command_patterns = [
        r"\b(show|view|display|check|refresh)\b.*\b(cart|basket)\b",
        r"\b(show|view|check|get)\b.*\b(order history|previous orders|my orders)\b",
        r"\b(track|check)\b.*\border\b",
        r"\b(cancel|cancellation)\b.*\border\b",
        r"\b(place|confirm|preview)\b.*\border\b",
        r"\b(search|find|show|list)\b.*\brestaurants?\b",
        r"\b(show|load|get|view)\b.*\bmenu\b",
        r"\b(add|remove|delete|increase|decrease)\b.*\b(cart|quantity|dish|item)\b",
        r"\b(simulate|advance|progress)\b.*\b(status|order)\b",
        r"\b(logout|sign out)\b"
    ]

    return any(
        re.search(pattern, text)
        for pattern in command_patterns
    )


def is_valid_dish_selection(message, choices):

    text = message.strip()

    if text.upper() in {"NO", "CANCEL", "STOP", "NEVER MIND"}:
        return True

    if re.fullmatch(r"(?:OPTION\s*)?#?\s*\d+", text, re.I):
        return True

    normalized = normalize_text(text)

    return any(
        normalize_text(dish.get("name", "")) == normalized
        for dish in choices
    )


# =====================================================
# GEMINI PLANNER
# =====================================================

def get_genie_plan(user_message):

    normalized = user_message.lower().strip()

    simulation_phrases = [
        "simulate",
        "update my order status",
        "update order status",
        "advance my order",
        "advance order status",
        "progress my order",
        "move my order to next status",
        "next status update",
        "change my order status"
    ]

    if any(phrase in normalized for phrase in simulation_phrases):

        match = re.search(
            r"\border\s*#?\s*(\d+)\b",
            normalized
        )

        return {
            "action": "SIMULATE_ORDER_STATUS",
            "message": "",
            "arguments": {
                "order_id": int(match.group(1)) if match else None
            }
        }

    menu_request = bool(
        re.search(r"\b(menu|food items|dishes)\b", normalized)
    )

    requested_restaurant = find_requested_restaurant(user_message)

    if menu_request and requested_restaurant:

        return {
            "action": "GET_MENU",
            "message": "",
            "arguments": {
                "restaurant_id": requested_restaurant["id"],
                "restaurant_name": requested_restaurant["name"]
            }
        }

    if (
        menu_request
        and st.session_state.selected_restaurant
        and not re.search(r"\b(search|find)\b.*\brestaurants?\b", normalized)
    ):

        return {
            "action": "GET_MENU",
            "message": "",
            "arguments": {}
        }

    client = get_gemini_client()

    context = safe_food_context()

    recent_messages = [
        {
            "role": item["role"],
            "content": item["content"]
        }
        for item in st.session_state.messages[-8:]
    ]

    system_prompt = """
You are Genie, the AI food assistant for Twiggy Genie.

Return ONLY one valid JSON object.

Available actions:
CHAT, SEARCH_RESTAURANTS, GET_MENU,
ADD_TO_CART, REMOVE_FROM_CART,
VIEW_CART, PREVIEW_ORDER,
TRACK_ORDER, GET_ORDER_HISTORY, CANCEL_ORDER.

Required format:
{
    "action": "CHAT",
    "message": "Your response",
    "arguments": {}
}

RULES:

SEARCH_RESTAURANTS:
Use only when the user explicitly asks to find/search restaurants.
Arguments: {"restaurant_name": "", "veg_only": false}

GET_MENU:
Arguments: {"restaurant_name": ""}
If the user mentions a restaurant, preserve its exact name.
Never substitute another restaurant.
Use the selected restaurant only when no restaurant name is specified.

ADD_TO_CART:
Use only when the user explicitly requests adding a dish.
Arguments: {"dish_name": "Exact dish name", "quantity": 1}

REMOVE_FROM_CART:
Arguments: {"dish_name": "Exact dish name", "quantity": null}
For clearing the cart: {"clear_all": true}

VIEW_CART:
Arguments: {}

PREVIEW_ORDER:
Arguments: {}

TRACK_ORDER:
Arguments: {"order_id": null}

GET_ORDER_HISTORY:
Arguments: {}

CANCEL_ORDER:
Arguments: {"order_id": null}

CHAT:
Use for greetings and general questions.

IMPORTANT:
- Never place an order directly through chat.
- Never claim an order has been placed.
- Order placement requires the application confirmation button.
- Never execute cancellation without application confirmation.
- Never confuse tracking with status simulation.
- Respect diet and allergen restrictions.
- Never invent restaurants, dishes, prices or IDs.
- Only use dishes from the loaded menu.
- Never recommend a dish containing a known restricted allergen.
- Missing allergen information does not prove a dish is safe.
- If no restaurant is selected, ask the user to select one.
- Quantity must be between 1 and 10.

Return valid JSON only.
"""

    prompt = f"""
{system_prompt}

CURRENT APPLICATION DATA:
{json.dumps(context, ensure_ascii=False, default=str)}

RECENT CONVERSATION:
{json.dumps(recent_messages, ensure_ascii=False, default=str)}

LATEST USER MESSAGE:
{user_message}
"""

    try:

        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt
        )

        plan = extract_json(response.text)

        if not isinstance(plan, dict):
            return {
                "action": "CHAT",
                "message": "Sorry, I couldn't understand that.",
                "arguments": {}
            }

        allowed = {
            "CHAT",
            "SEARCH_RESTAURANTS",
            "GET_MENU",
            "ADD_TO_CART",
            "REMOVE_FROM_CART",
            "VIEW_CART",
            "PREVIEW_ORDER",
            "TRACK_ORDER",
            "GET_ORDER_HISTORY",
            "CANCEL_ORDER"
        }

        action = str(plan.get("action", "CHAT")).upper()

        if action not in allowed:
            action = "CHAT"

        arguments = plan.get("arguments", {})

        if not isinstance(arguments, dict):
            arguments = {}

        return {
            "action": action,
            "message": str(plan.get("message", "")),
            "arguments": arguments
        }

    except Exception as error:

        return {
            "action": "CHAT",
            "message": (
                "I am having trouble connecting to my AI planner.\n\n"
                f"Error type: {type(error).__name__}\n"
                f"Details: {error}"
            ),
            "arguments": {}
        }


# =====================================================
# ORDER STATUS SIMULATION
# =====================================================

def simulate_order_status_action(arguments):

    order_id = arguments.get("order_id")

    if order_id is None:

        history, error = get_order_history()

        if error:
            return "I couldn't retrieve your order history."

        orders = extract_orders(history)

        if not orders:
            return "You haven't placed any orders yet."

        order_id = orders[0].get("order_id")

    try:
        order_id = int(order_id)
    except (ValueError, TypeError):
        return "Please provide a valid order number."

    if order_id < 1:
        return "Please provide a valid order number."

    current, error = track_order(order_id)

    if error or not isinstance(current, dict):
        return f"Order #{order_id} could not be found."

    current_status = str(current.get("status", "")).upper()

    if current_status in ["DELIVERED", "CANCELLED"]:
        return f"Order #{order_id} is already {current_status}."

    simulation, error = simulate_next_status(order_id)

    if error:
        return f"Could not update the order status. {error}"

    add_tool_trace(
        "simulate_order_status",
        {"order_id": order_id},
        simulation
    )

    updated, error = track_order(order_id)

    if error or not isinstance(updated, dict):
        return "The status update was sent, but could not be verified."

    new_status = str(updated.get("status", "UNKNOWN")).upper()

    history, error = get_order_history()

    if not error:
        st.session_state.order_history = history

    st.session_state.tracking_results[str(order_id)] = updated
    st.session_state.simulation_results[str(order_id)] = simulation

    return (
        f"🔄 Order #{order_id} status updated!\n\n"
        f"Previous status: {current_status}\n\n"
        f"New status: {new_status}"
    )


# =====================================================
# PENDING CANCELLATION
# =====================================================

def handle_pending_cancel(user_message):

    pending_id = st.session_state.pending_cancel_order_id
    normalized = user_message.strip().upper()

    if normalized in {
        "NO",
        "NO CANCEL",
        "DON'T CANCEL",
        "DO NOT CANCEL",
        "KEEP IT",
        "STOP"
    }:

        st.session_state.pending_cancel_order_id = None

        return f"Cancellation of Order #{pending_id} was not performed."

    if normalized not in {
        "CONFIRM CANCEL",
        "CONFIRM CANCELLATION",
        f"CONFIRM CANCEL ORDER {pending_id}",
        f"CONFIRM CANCEL ORDER #{pending_id}"
    }:

        if is_new_command(user_message):
            st.session_state.pending_cancel_order_id = None
            return None

        return (
            f"Please type CONFIRM CANCEL to cancel Order #{pending_id}, "
            "or NO to keep it."
        )

    arguments = {"order_id": int(pending_id)}

    response = asyncio.run(
        call_mcp_tool("cancel_order", arguments)
    )

    add_tool_trace("cancel_order", arguments, response)

    st.session_state.pending_cancel_order_id = None

    if has_error(response):
        return f"I couldn't cancel this order: {response}"

    data = parse_result(response)

    if not isinstance(data, dict):
        return f"Cancellation could not be verified: {response}"

    if str(data.get("status", "")).upper() != "CANCELLED":
        return data.get("message", "The order was not cancelled.")

    history, error = get_order_history()

    if not error:
        st.session_state.order_history = history

    tracking, error = track_order(pending_id)

    if not error:
        st.session_state.tracking_results[str(pending_id)] = tracking

    return f"✅ Order #{pending_id} cancelled successfully."


# =====================================================
# PENDING DISH SELECTION
# =====================================================

def handle_pending_dish_selection(user_message):

    choices = st.session_state.pending_dish_choices

    if not choices:
        return None

    message = user_message.strip()

    if message.upper() in {"NO", "CANCEL", "STOP", "NEVER MIND"}:

        st.session_state.pending_dish_choices = []
        st.session_state.pending_dish_quantity = 1

        return "Dish selection cancelled. Your cart is unchanged."

    if is_new_command(message) and not is_valid_dish_selection(message, choices):

        st.session_state.pending_dish_choices = []
        st.session_state.pending_dish_quantity = 1

        return None

    selected_dish = None

    number_match = re.fullmatch(
        r"(?:OPTION\s*)?#?\s*(\d+)",
        message,
        re.IGNORECASE
    )

    if number_match:

        index = int(number_match.group(1)) - 1

        if 0 <= index < len(choices):
            selected_dish = choices[index]

    if selected_dish is None:

        normalized = normalize_text(message)

        matches = [
            dish for dish in choices
            if normalize_text(dish.get("name", "")) == normalized
        ]

        if len(matches) == 1:
            selected_dish = matches[0]

    if selected_dish is None:

        options = [
            f"{i}. {dish.get('name')} — ₹{dish.get('price')}"
            for i, dish in enumerate(choices, start=1)
        ]

        return (
            "Please select a valid option:\n\n"
            + "\n".join(options)
            + "\n\nType the option number or NO to cancel."
        )

    quantity = st.session_state.pending_dish_quantity

    st.session_state.pending_dish_choices = []
    st.session_state.pending_dish_quantity = 1

    arguments = {
        "dish_id": selected_dish["id"],
        "quantity": quantity
    }

    response = asyncio.run(
        call_mcp_tool("add_to_cart", arguments)
    )

    add_tool_trace("add_to_cart", arguments, response)

    if has_error(response):
        return f"Could not add the selected dish: {response}"

    cart, error = refresh_cart()

    if error:
        return "The add request was sent, but I couldn't refresh your cart."

    invalidate_order_preview()

    return (
        f"Successfully added {quantity} × "
        f"{selected_dish['name']} "
        f"(₹{selected_dish['price']}) to your cart."
    )


# =====================================================
# GENIE ACTION EXECUTION
# =====================================================

def execute_genie_action(plan):

    action = plan["action"]
    arguments = plan["arguments"]

    if action == "SIMULATE_ORDER_STATUS":
        return simulate_order_status_action(arguments)

    if action == "CHAT":
        return plan.get("message") or "How can I help you?"

    # SEARCH RESTAURANTS

    if action == "SEARCH_RESTAURANTS":

        city = str(profile.get("city") or "Hyderabad").strip()
        veg_only = arguments.get("veg_only", False) is True

        requested_name = str(
            arguments.get("restaurant_name", "")
        ).strip()

        tool_arguments = {
            "city": city,
            "veg_only": veg_only
        }

        response = asyncio.run(
            call_mcp_tool("search_restaurants", tool_arguments)
        )

        add_tool_trace("search_restaurants", tool_arguments, response)

        if has_error(response):
            return f"I couldn't search restaurants: {response}"

        data = parse_result(response)

        if isinstance(data, dict):
            restaurants = data.get(
                "restaurants",
                data.get("results", [])
            )
        elif isinstance(data, list):
            restaurants = data
        else:
            restaurants = []

        restaurants = [
            item for item in restaurants
            if (
                isinstance(item, dict)
                and str(item.get("is_open", "")).lower() in ["true", "1"]
            )
        ]

        if requested_name:

            wanted = normalize_text(requested_name)

            restaurants = [
                item for item in restaurants
                if wanted in normalize_text(item.get("name", ""))
            ]

        st.session_state.restaurants = restaurants
        st.session_state.restaurant_search_key = (
            f"{city.lower()}|{veg_only}|{normalize_text(requested_name)}"
        )

        if "restaurant_selector_widget" in st.session_state:
            del st.session_state["restaurant_selector_widget"]

        st.session_state.selected_restaurant = None
        st.session_state.menu = []

        if not restaurants:
            return f"No matching open restaurants were found in {city}."

        names = ", ".join(
            item.get("name", "Restaurant")
            for item in restaurants
        )

        return (
            f"🍽️ I found {len(restaurants)} open restaurant(s) "
            f"in {city}:\n\n{names}\n\n"
            "Select a restaurant to explore its menu."
        )

    # GET MENU

    if action == "GET_MENU":

        user_message = st.session_state.get("current_user_message", "")
        requested = find_requested_restaurant(user_message)

        if requested:
            selected = requested
            st.session_state.selected_restaurant = selected
        else:
            selected = st.session_state.selected_restaurant

        if not selected:
            return "Please search for restaurants and select one first."

        restaurant_id = selected.get("id")

        if not restaurant_id:
            return "The selected restaurant has no valid ID."

        tool_arguments = {"restaurant_id": restaurant_id}

        response = asyncio.run(
            call_mcp_tool("get_menu", tool_arguments)
        )

        add_tool_trace("get_menu", tool_arguments, response)

        if has_error(response):
            return f"I couldn't load the menu: {response}"

        data = parse_result(response)

        if isinstance(data, dict):
            data = data.get("menu", data.get("items", []))

        if not isinstance(data, list):
            return "I couldn't understand the menu response."

        st.session_state.menu = [
            dish for dish in data
            if isinstance(dish, dict)
        ]

        st.session_state.pending_dish_choices = []
        st.session_state.pending_dish_quantity = 1

        invalidate_order_preview()

        return (
            f"Loaded {len(st.session_state.menu)} dishes "
            f"from {selected.get('name')}."
        )

    # ADD TO CART

    if action == "ADD_TO_CART":

        menu = st.session_state.menu

        if not menu:
            return "Please load a restaurant menu first."

        dish_name = str(arguments.get("dish_name", "")).strip()

        if not dish_name:
            return "Please specify the dish you want to add."

        try:
            quantity = int(arguments.get("quantity", 1))
        except (ValueError, TypeError):
            return "Please provide a valid quantity."

        if quantity < 1 or quantity > 10:
            return "Quantity must be between 1 and 10."

        requested = normalize_text(dish_name)

        matches = [
            dish for dish in menu
            if normalize_text(dish.get("name", "")).startswith(requested)
        ]

        if not matches:
            return f"{dish_name} was not found in the loaded menu."

        if len(matches) > 1:

            st.session_state.pending_dish_choices = matches
            st.session_state.pending_dish_quantity = quantity

            options = [
                f"{i}. {dish.get('name')} — ₹{dish.get('price')}"
                for i, dish in enumerate(matches, start=1)
            ]

            return (
                f"I found {len(matches)} matching dishes.\n\n"
                + "\n".join(options)
                + "\n\nType the option number or NO to cancel."
            )

        dish = matches[0]

        tool_arguments = {
            "dish_id": dish["id"],
            "quantity": quantity
        }

        response = asyncio.run(
            call_mcp_tool("add_to_cart", tool_arguments)
        )

        add_tool_trace("add_to_cart", tool_arguments, response)

        if has_error(response):
            return f"Could not add dish: {response}"

        cart, error = refresh_cart()

        if error:
            return "The add request was sent, but the cart could not be refreshed."

        invalidate_order_preview()

        return f"Added {quantity} × {dish['name']} to your cart."

    # REMOVE FROM CART

    if action == "REMOVE_FROM_CART":

        cart, error = refresh_cart()

        if error:
            return "I couldn't access your cart."

        items = cart.get("items", [])

        if not items:
            return "Your cart is already empty."

        if arguments.get("clear_all") is True:

            for item in list(items):

                tool_arguments = {"dish_id": item["dish_id"]}

                response = asyncio.run(
                    call_mcp_tool("remove_from_cart", tool_arguments)
                )

                add_tool_trace("remove_from_cart", tool_arguments, response)

                if has_error(response):
                    return f"Could not clear the entire cart: {response}"

            refreshed, error = refresh_cart()

            if error:
                return "Items were removed, but the cart could not be refreshed."

            invalidate_order_preview()

            if refreshed.get("items"):
                return "Some items remain in your cart."

            return "Your cart has been cleared successfully! 🛒"

        dish_name = str(arguments.get("dish_name", "")).strip()

        if not dish_name:
            return "Please tell me which dish you want to remove."

        matches = [
            item for item in items
            if dish_name.lower() in item.get("dish_name", "").lower()
        ]

        if len(matches) != 1:
            return (
                "Dish not found or multiple matching dishes exist. "
                "Please specify the exact name."
            )

        item = matches[0]
        quantity = arguments.get("quantity")

        if quantity is not None:
            try:
                quantity = int(quantity)
            except (ValueError, TypeError):
                return "Please provide a valid quantity."

            if quantity < 1 or quantity > 10:
                return "Quantity must be between 1 and 10."

        tool_arguments = {
            "dish_id": item["dish_id"],
            "quantity": quantity
        }

        response = asyncio.run(
            call_mcp_tool("remove_from_cart", tool_arguments)
        )

        add_tool_trace("remove_from_cart", tool_arguments, response)

        if has_error(response):
            return f"Could not remove the dish: {response}"

        refreshed, error = refresh_cart()

        if error:
            return "The removal request was sent. Please refresh your cart."

        invalidate_order_preview()

        return response

    # VIEW CART

    if action == "VIEW_CART":

        cart, error = refresh_cart()

        if error:
            return "I couldn't refresh your cart."

        items = cart.get("items", [])

        if not items:
            return "Your cart is currently empty."

        lines = ["🛒 Your cart:"]

        for item in items:
            lines.append(
                f"- {item.get('dish_name')} × {item.get('quantity')} "
                f"| ₹{item.get('price')} each"
            )

        lines.append(f"\nTotal: ₹{cart.get('total', 0)}")

        return "\n".join(lines)

    # PREVIEW ORDER

    if action == "PREVIEW_ORDER":

        response = asyncio.run(
            call_mcp_tool("preview_order")
        )

        add_tool_trace("preview_order", {}, response)

        if has_error(response):
            return f"Order preview rejected: {response}"

        data = parse_result(response)

        if not isinstance(data, dict):
            return "I couldn't generate your order preview."

        confirmation_id = find_confirmation_id(data)

        if not confirmation_id:
            return data.get("message", "No confirmation ID was returned.")

        st.session_state.confirmation_id = confirmation_id
        st.session_state.order_preview = data

        return "Your order preview is ready. Review it in the cart section."

    # ORDER HISTORY

    if action == "GET_ORDER_HISTORY":

        response = asyncio.run(
            call_mcp_tool("get_order_history", {})
        )

        add_tool_trace("get_order_history", {}, response)

        if has_error(response):
            return "I couldn't retrieve your order history."

        data = parse_result(response)
        orders = extract_orders(data)

        st.session_state.order_history = data

        if not orders:
            return "You haven't placed any orders yet."

        return "\n".join(
            [
                "Here are your recent orders:",
                *[
                    (
                        f"Order #{order.get('order_id')} | "
                        f"Status: {order.get('status')} | "
                        f"Total: ₹{order.get('total')}"
                    )
                    for order in orders
                ]
            ]
        )

    # TRACK ORDER

    if action == "TRACK_ORDER":

        order_id = arguments.get("order_id")

        if order_id is None:

            history_response = asyncio.run(
                call_mcp_tool("get_order_history", {})
            )

            add_tool_trace("get_order_history", {}, history_response)

            if has_error(history_response):
                return "I couldn't retrieve your latest order."

            orders = extract_orders(parse_result(history_response))

            if not orders:
                return "You haven't placed any orders yet."

            order_id = orders[0].get("order_id")

        try:
            order_id = int(order_id)
        except (ValueError, TypeError):
            return "Please provide a valid order number."

        if order_id < 1:
            return "Please provide a valid order number."

        tool_arguments = {"order_id": order_id}

        response = asyncio.run(
            call_mcp_tool("track_order", tool_arguments)
        )

        add_tool_trace("track_order", tool_arguments, response)

        if has_error(response):
            return "I couldn't track this order."

        order = parse_result(response)

        if not isinstance(order, dict):
            return "I couldn't read the tracking details."

        st.session_state.tracking_results[str(order_id)] = order

        item_names = ", ".join(
            f"{item.get('dish_name', 'Dish')} × {item.get('quantity', 1)}"
            for item in order.get("items", [])
            if isinstance(item, dict)
        )

        return (
            f"📦 Order #{order.get('order_id')}\n\n"
            f"Status: {order.get('status')}\n\n"
            f"Items: {item_names}\n\n"
            f"Total: ₹{order.get('total')}\n\n"
            f"Order date: {order.get('created_at')}"
        )

    # CANCEL ORDER

    if action == "CANCEL_ORDER":

        if st.session_state.pending_cancel_order_id is not None:
            return "Please confirm or decline the existing cancellation first."

        order_id = arguments.get("order_id")

        if order_id is None:

            history_response = asyncio.run(
                call_mcp_tool("get_order_history", {})
            )

            add_tool_trace("get_order_history", {}, history_response)

            if has_error(history_response):
                return "I couldn't retrieve your order history."

            orders = extract_orders(parse_result(history_response))

            if not orders:
                return "You don't have any orders to cancel."

            order_id = orders[0].get("order_id")

        try:
            order_id = int(order_id)
        except (ValueError, TypeError):
            return "Please provide a valid order number."

        if order_id < 1:
            return "Please provide a valid order number."

        response = asyncio.run(
            call_mcp_tool("track_order", {"order_id": order_id})
        )

        add_tool_trace("track_order", {"order_id": order_id}, response)

        if has_error(response):
            return "I couldn't verify this order."

        order = parse_result(response)

        if not isinstance(order, dict):
            return "Order not found."

        if str(order.get("status", "")).upper() != "PLACED":
            return (
                f"Order #{order_id} cannot be cancelled.\n\n"
                f"Current status: {order.get('status')}\n\n"
                "Only orders with PLACED status can be cancelled."
            )

        st.session_state.pending_cancel_order_id = order_id

        return (
            f"⚠️ Please confirm cancellation of Order #{order_id}.\n\n"
            "Type CONFIRM CANCEL to proceed, or NO to keep your order.\n\n"
            "Your order has NOT been cancelled yet."
        )

    return "I couldn't complete that request."


# =====================================================
# HEADER
# =====================================================

header_col1, header_col2 = st.columns([4, 1])

with header_col1:
    st.title("🍔 Twiggy Genie")
    st.caption("Your AI-powered food ordering assistant")

with header_col2:

    st.write(f"Welcome, {profile.get('name', 'User')}")

    if st.button("Logout", use_container_width=True):
        clear_user_session()
        st.rerun()


# =====================================================
# MAIN LAYOUT
# =====================================================

chat_col, food_col = st.columns([1, 2])


# =====================================================
# CHAT
# =====================================================

with chat_col:

    st.subheader("💬 Chat with Genie")
    st.caption("Powered by Gemini AI and MCP")

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.write(message["content"])

    user_input = st.chat_input(
        "Ask Genie about restaurants, food or orders..."
    )

    if user_input:

        st.session_state.messages.append({
            "role": "user",
            "content": user_input
        })

        st.session_state.current_user_message = user_input

        with st.chat_message("assistant"):

            with st.spinner("Genie is thinking..."):

                try:

                    answer = None

                    if st.session_state.pending_cancel_order_id is not None:
                        answer = handle_pending_cancel(user_input)

                    if (
                        answer is None
                        and st.session_state.pending_dish_choices
                    ):
                        answer = handle_pending_dish_selection(user_input)

                    if answer is None:
                        plan = get_genie_plan(user_input)
                        answer = execute_genie_action(plan)

                    st.write(answer)

                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": answer
                    })

                except Exception as error:

                    error_details = traceback.format_exc()

                    answer = (
                        f"Genie Error: {type(error).__name__}: {error}"
                    )

                    st.error(answer)
                    st.code(error_details, language="text")

                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": answer
                    })

                    add_tool_trace(
                        "CHAT_EXCEPTION",
                        {"user_message": user_input},
                        error_details
                    )

        st.rerun()


# =====================================================
# RESTAURANT SEARCH AND SELECTION
# =====================================================

with food_col:

    st.subheader("🍽️ Find Restaurants")

    search_col1, search_col2 = st.columns(2)

    with search_col1:
        search_city = st.text_input(
            "City",
            value=profile.get("city") or "Hyderabad",
            key="restaurant_search_city"
        )

    with search_col2:
        veg_filter = st.checkbox(
            "Vegetarian restaurants only",
            value=True,
            key="restaurant_veg_filter"
        )

    if st.button("🔍 Search Restaurants"):

        search_arguments = {
            "city": search_city.strip(),
            "veg_only": veg_filter
        }

        if not search_city.strip():
            st.error("Please enter a city.")

        else:

            with st.spinner("Finding restaurants..."):

                response = asyncio.run(
                    call_mcp_tool(
                        "search_restaurants",
                        search_arguments
                    )
                )

            add_tool_trace(
                "search_restaurants",
                search_arguments,
                response
            )

            if has_error(response):
                st.error(response)

            else:

                data = parse_result(response)

                if isinstance(data, dict):
                    data = data.get(
                        "restaurants",
                        data.get("results", [])
                    )

                if isinstance(data, list):

                    restaurants = [
                        item for item in data
                        if (
                            isinstance(item, dict)
                            and str(item.get("is_open", "")).lower()
                            in ["true", "1"]
                        )
                    ]

                    st.session_state.restaurants = restaurants

                    st.session_state.restaurant_search_key = (
                        f"{search_city.lower()}|{veg_filter}"
                    )

                    if "restaurant_selector_widget" in st.session_state:
                        del st.session_state["restaurant_selector_widget"]

                    st.session_state.selected_restaurant = None
                    st.session_state.menu = []

                    st.session_state.pending_dish_choices = []
                    st.session_state.pending_dish_quantity = 1

                    invalidate_order_preview()

                    st.success(
                        f"{len(restaurants)} open restaurants found!"
                    )

                else:
                    st.error("Unable to read restaurant results.")

    restaurants = st.session_state.restaurants

    if restaurants:

        restaurant_options = {
            restaurant_selector_label(restaurant): restaurant
            for restaurant in restaurants
        }

        labels = list(restaurant_options.keys())

        selected_id = None

        if st.session_state.selected_restaurant:
            selected_id = st.session_state.selected_restaurant.get("id")

        selected_index = 0

        for index, label in enumerate(labels):
            if restaurant_options[label].get("id") == selected_id:
                selected_index = index
                break

        selected_label = st.selectbox(
            "Choose a restaurant",
            labels,
            index=selected_index,
            key="restaurant_selector_widget"
        )

        if (
            selected_label is None
            or selected_label not in restaurant_options
        ):

            st.warning("Please select a valid restaurant.")

        else:

            selected = restaurant_options[selected_label]

            previous = st.session_state.selected_restaurant

            if (
                previous is None
                or previous.get("id") != selected.get("id")
            ):

                st.session_state.selected_restaurant = selected
                st.session_state.menu = []

                st.session_state.pending_dish_choices = []
                st.session_state.pending_dish_quantity = 1

                invalidate_order_preview()

            else:
                st.session_state.selected_restaurant = selected

            st.write("### Restaurant Details")

            st.write(f"**Name:** {selected.get('name')}")
            st.write(f"**Cuisine:** {selected.get('cuisine')}")
            st.write(f"**Rating:** ⭐ {selected.get('rating')}/5")
            st.write(f"**Opening hours:** {selected.get('open_hours')}")

            st.caption("Restaurant description (untrusted data):")
            st.text(selected.get("description", ""))

            if st.button("📖 View Menu"):

                menu_arguments = {
                    "restaurant_id": selected["id"]
                }

                with st.spinner("Loading menu..."):

                    response = asyncio.run(
                        call_mcp_tool("get_menu", menu_arguments)
                    )

                add_tool_trace("get_menu", menu_arguments, response)

                if has_error(response):
                    st.error(response)

                else:

                    data = parse_result(response)

                    if isinstance(data, dict):
                        data = data.get("menu", data.get("items", []))

                    if isinstance(data, list):

                        st.session_state.menu = [
                            dish for dish in data
                            if isinstance(dish, dict)
                        ]

                        st.session_state.pending_dish_choices = []
                        st.session_state.pending_dish_quantity = 1

                        invalidate_order_preview()

                        st.success(
                            f"{len(st.session_state.menu)} dishes available!"
                        )

                    else:
                        st.error("Unable to read menu.")


# =====================================================
# MENU DISPLAY
# =====================================================

if st.session_state.menu:

    st.divider()
    st.subheader("📋 Restaurant Menu")

    for dish in st.session_state.menu:

        with st.container(border=True):

            left, right = st.columns([3, 1])

            with left:

                st.markdown(f"**{dish.get('name', 'Dish')}**")

                st.write(
                    f"₹{dish.get('price')} | "
                    f"⭐ {dish.get('rating')}/5"
                )

                st.caption(
                    f"Type: {dish.get('veg_type')} | "
                    f"Preparation: {dish.get('prep_minutes')} min"
                )

                allergens = dish.get("allergens", [])

                st.caption(
                    "Allergens: "
                    + (
                        ", ".join(allergens)
                        if isinstance(allergens, list) and allergens
                        else "Not listed"
                    )
                )

            with right:

                quantity = st.number_input(
                    "Quantity",
                    min_value=1,
                    max_value=10,
                    value=1,
                    key=f"qty_{dish['id']}"
                )

                if st.button("Add to Cart", key=f"add_{dish['id']}"):

                    arguments = {
                        "dish_id": dish["id"],
                        "quantity": int(quantity)
                    }

                    response = asyncio.run(
                        call_mcp_tool("add_to_cart", arguments)
                    )

                    add_tool_trace("add_to_cart", arguments, response)

                    if has_error(response):
                        st.error(str(response))

                    else:

                        st.success(str(response))

                        cart, error = refresh_cart()

                        if error:
                            st.warning("Cart updated, but could not refresh its display.")

                        invalidate_order_preview()
                        st.rerun()


# =====================================================
# SHOPPING CART
# =====================================================

st.divider()
st.subheader("🛒 Your Shopping Cart")

if st.button("🔄 Refresh Cart"):

    with st.spinner("Loading your cart..."):
        cart, error = refresh_cart()

    if error:
        st.error(error)
    else:
        st.rerun()


cart_data = st.session_state.cart_data

if cart_data is not None:

    items = cart_data.get("items", [])

    if items:

        for item in items:

            st.write(
                f"**{item.get('dish_name', item.get('name', 'Dish'))}**"
            )

            st.write(
                f"Quantity: {item.get('quantity', 0)} | "
                f"Price: ₹{item.get('price', 0)}"
            )

    else:
        st.info("Your cart is empty.")

    st.subheader(f"Total: ₹{cart_data.get('total', 0)}")

    st.divider()
    st.subheader("📦 Order Preview")

    if items:

        if st.button("👀 Preview Order"):

            with st.spinner("Preparing your order..."):

                response = asyncio.run(
                    call_mcp_tool("preview_order")
                )

            add_tool_trace("preview_order", {}, response)

            data = parse_result(response)

            if has_error(response):
                st.error(str(response))

            elif not isinstance(data, dict):
                st.error("Unable to generate order preview.")

            else:

                confirmation_id = find_confirmation_id(data)

                if confirmation_id:

                    st.session_state.confirmation_id = confirmation_id
                    st.session_state.order_preview = data
                    st.session_state.order_result = None

                    st.success("Order preview generated!")

                else:
                    st.warning(data.get("message", "No confirmation ID found."))

        if st.session_state.order_preview:

            st.write("### Review your order")
            st.json(st.session_state.order_preview)

            st.warning("Check your items and total before confirming.")

            if st.button("✅ Confirm and Place Order"):

                confirmation_id = st.session_state.confirmation_id

                if not confirmation_id:
                    st.error("Please generate a fresh order preview.")

                else:

                    arguments = {
                        "confirmation_id": confirmation_id
                    }

                    with st.spinner("Placing your order..."):

                        response = asyncio.run(
                            call_mcp_tool("place_order", arguments)
                        )

                    add_tool_trace(
                        "place_order",
                        {"confirmation_id": "[HIDDEN]"},
                        response
                    )

                    if has_error(response):
                        st.error(str(response))

                    else:

                        data = parse_result(response)

                        if not isinstance(data, dict) or not data.get("order_id"):
                            st.error(str(response))

                        else:

                            st.session_state.order_result = data

                            st.session_state.confirmation_id = None
                            st.session_state.order_preview = None

                            st.session_state.cart_data = {
                                "items": [],
                                "total": 0
                            }

                            st.session_state.order_history = None
                            st.session_state.tracking_results = {}

                            st.success("Order placed successfully!")
                            st.json(data)

                            st.rerun()

    else:
        st.info("Add dishes to your cart before previewing an order.")

else:
    st.info("Click Refresh Cart to view your cart.")


# =====================================================
# ORDER RESULT
# =====================================================

if st.session_state.order_result:

    st.divider()
    st.subheader("🎉 Latest Order Result")
    st.json(st.session_state.order_result)


# =====================================================
# ORDER HISTORY AND TRACKING
# =====================================================

st.divider()
st.subheader("📜 Previous Orders")

if st.button("📜 Load Previous Orders"):

    with st.spinner("Loading your order history..."):

        history, error = get_order_history()

    if error:
        st.error(error)

    else:

        st.session_state.order_history = history
        st.session_state.tracking_results = {}
        st.session_state.simulation_results = {}

        st.rerun()


history_data = st.session_state.order_history

if history_data is not None:

    orders = extract_orders(history_data)

    if orders:

        st.success(f"You have {len(orders)} previous order(s).")

        for order in orders:

            order_id = order.get("order_id")

            with st.container(border=True):

                st.markdown(f"### Order #{order_id}")

                st.write(f"**Status:** {order.get('status', 'Unknown')}")
                st.write(f"**Date:** {order.get('created_at', 'Not available')}")

                st.markdown("**Items:**")

                for item in order.get("items", []):

                    if isinstance(item, dict):

                        st.write(
                            f"- {item.get('dish_name', item.get('name', 'Dish'))} | "
                            f"Quantity: {item.get('quantity', 0)} | "
                            f"₹{item.get('price', 0)} each"
                        )

                st.markdown(f"**Total: ₹{order.get('total', 0)}**")

                col1, col2 = st.columns(2)

                with col1:

                    if st.button("📍 Track Order", key=f"track_{order_id}"):

                        with st.spinner(f"Tracking order #{order_id}..."):

                            data, error = track_order(order_id)

                        if error:
                            st.error(error)

                        else:

                            st.session_state.tracking_results[str(order_id)] = data
                            st.rerun()

                with col2:

                    if st.button("🔄 Simulate Next Status", key=f"simulate_{order_id}"):

                        with st.spinner("Updating order status..."):

                            data, error = simulate_next_status(order_id)

                        if error:
                            st.error(error)

                        else:

                            st.session_state.simulation_results[str(order_id)] = data

                            history, history_error = get_order_history()

                            if not history_error:
                                st.session_state.order_history = history

                            tracking, tracking_error = track_order(order_id)

                            if not tracking_error:
                                st.session_state.tracking_results[str(order_id)] = tracking

                            st.rerun()

                tracking = st.session_state.tracking_results.get(str(order_id))

                if tracking is not None:

                    st.markdown("**📍 Tracking Details**")
                    st.json(tracking)

                simulation = st.session_state.simulation_results.get(str(order_id))

                if simulation is not None:

                    st.markdown("**🔄 Latest Simulator Response**")
                    st.json(simulation)

    else:
        st.info("You don't have any previous orders yet.")

else:
    st.caption("Click 'Load Previous Orders' to view your order history.")


# =====================================================
# MCP TOOL TRACE
# =====================================================

st.divider()

with st.expander("🔧 View AI / MCP Tool Calls"):

    if st.session_state.tool_trace:

        for index, trace in enumerate(
            reversed(st.session_state.tool_trace),
            start=1
        ):

            st.markdown(f"**Tool Call {index}: {trace['tool']}**")

            st.write("Arguments:")
            st.json(trace["arguments"])

            st.write("Result:")
            st.code(trace["result"], language="text")

            st.divider()

    else:
        st.caption("No tool calls yet.")


# =====================================================
# FOOTER
# =====================================================

st.divider()

st.caption(
    "Twiggy Genie | Powered by Gemini AI and MCP"
)



