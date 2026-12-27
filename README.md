# Twiggy Genie 🍔

### AI-Powered Food Ordering Assistant with MCP

Twiggy Genie is an AI-powered food ordering application that helps users discover restaurants, explore menus, manage shopping carts, place orders, and track deliveries through a conversational interface.

## Features

- User registration and login with token-based authentication.
- Restaurant discovery with city and dietary preferences.
- Restaurant menu browsing and dish availability.
- AI-powered conversational assistant using Google Gemini.
- Model Context Protocol (MCP) integration.
- Add, remove, and view cart items.
- Order preview and confirmation before placement.
- Order tracking and order history.
- Delivery status simulation.
- User-specific cart and order management.

## Technology Stack

**Frontend**
- Python
- Streamlit
- Google Gemini API

**Backend**
- Python
- FastAPI
- SQLAlchemy
- SQLite
- Model Context Protocol (MCP)
- Uvicorn

## Project Structure

```text
twiggy-genie/
├── backend/
│   ├── data/
│   │   ├── dishes.csv
│   │   ├── dishes.json
│   │   ├── intents.json
│   │   ├── restaurants.csv
│   │   ├── restaurants.json
│   │   └── README.md
│   ├── auth.py
│   ├── cart.py
│   ├── main.py
│   ├── mcp_server.py
│   ├── orders.py
│   ├── test_mcp.py
│   └── requirements.txt
├── frontend/
│   ├── app.py
│   ├── main.py
│   └── requirements.txt
├── .gitignore
└── README.md
```

## Setup Instructions

### 1. Clone the Repository

```bash
git clone https://github.com/DharavathSandhya46/twiggy-genie.git
cd twiggy-genie
```

### 2. Set Up the Backend

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Start the backend:

```powershell
uvicorn main:app --host 127.0.0.1 --port 8000
```

Backend API: `http://127.0.0.1:8000`

API documentation: `http://127.0.0.1:8000/docs`

MCP endpoint: `http://127.0.0.1:8000/mcp/mcp`

### 3. Configure the Gemini API Key

Set your Google Gemini API key as an environment variable in the frontend terminal:

```powershell
$env:GEMINI_API_KEY = "YOUR_GEMINI_API_KEY"
```

Never commit API keys or other credentials to GitHub.

### 4. Set Up the Frontend

Open a second terminal from the project root:

```powershell
cd frontend
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Start Streamlit:

```powershell
python -m streamlit run app.py
```

Open the local URL displayed in the terminal.

## Testing

The backend includes an MCP test script.

Run it from the backend directory:

```powershell
python test_mcp.py
```

The MCP server exposes the following tools:

1. `search_restaurants`
2. `get_menu`
3. `add_to_cart`
4. `remove_from_cart`
5. `view_cart`
6. `preview_order`
7. `place_order`
8. `track_order`
9. `cancel_order`
10. `get_order_history`

Tested workflows include restaurant discovery, menu browsing, cart management, order preview, order placement, order tracking, order history, and order cancellation.

## Security

- Bearer-token authentication.
- User-specific cart and order records.
- Order confirmation before placement.
- Cancellation restrictions based on order status.
- API keys excluded from source control.

## Project Goal

Twiggy Genie demonstrates how conversational AI and Model Context Protocol can work together to create an interactive food ordering experience with backend integration.

**Developed for AccioJob India AI Open 2026 – Full Stack Developer Track.**