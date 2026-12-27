\# Twiggy Genie 🍔

\### AI-Powered Food Ordering Assistant with MCP



Twiggy Genie is an AI-powered food ordering application that helps users discover restaurants, explore menus, manage shopping carts, place orders, and track deliveries through a conversational interface.



\## Features



\- User registration and login with token-based authentication.

\- Restaurant discovery with location and dietary preferences.

\- Restaurant menu browsing and dish availability.

\- AI-powered conversational assistant using Google Gemini.

\- MCP integration for interacting with backend tools.

\- Add, remove, and view cart items.

\- Order preview and confirmation before placement.

\- Order tracking and order history.

\- Delivery status simulation.

\- User-specific cart and order management.



\## Technology Stack



\*\*Frontend\*\*

\- Python

\- Streamlit

\- Google Gemini API



\*\*Backend\*\*

\- Python

\- FastAPI

\- SQLAlchemy

\- SQLite

\- Model Context Protocol (MCP)

\- Uvicorn



\## Project Structure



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

│   ├── mcp\_server.py

│   ├── orders.py

│   ├── test\_mcp.py

│   └── requirements.txt

│

├── frontend/

│   ├── app.py

│   ├── main.py

│   └── requirements.txt

│

├── .gitignore

└── README.md

```



\## Setup Instructions



\### 1. Clone the repository



```bash

git clone https://github.com/DharavathSandhya46/twiggy-genie.git

cd twiggy-genie

```



\### 2. Set up the backend



```bash

cd backend

python -m venv venv

```



Activate the environment:



Windows PowerShell:



```powershell

.\\venv\\Scripts\\Activate.ps1

```



Install dependencies:



```bash

python -m pip install -r requirements.txt

```



Start the backend:



```bash

uvicorn main:app --host 127.0.0.1 --port 8000

```



Backend API: `http://127.0.0.1:8000`



API documentation: `http://127.0.0.1:8000/docs`



MCP endpoint: `http://127.0.0.1:8000/mcp`



\### 3. Configure the Gemini API key



Set your Google Gemini API key as an environment variable.



Windows PowerShell:



```powershell

$env:GEMINI\_API\_KEY="YOUR\_GEMINI\_API\_KEY"

```



Never commit API keys or other credentials to GitHub.



\### 4. Set up the frontend



Open a second terminal:



```powershell

cd frontend

python -m venv venv

.\\venv\\Scripts\\Activate.ps1

python -m pip install -r requirements.txt

```



Start Streamlit:



```powershell

python -m streamlit run app.py

```



Open the local URL displayed in the terminal.



\## Testing



The backend includes an MCP test script:



```bash

cd backend

python test\_mcp.py

```



Tested workflows include restaurant discovery, menu browsing, cart management, order preview, order placement, order tracking, and delivery status simulation.



\## Security



\- Bearer-token authentication.

\- User-specific cart and order records.

\- Order confirmation before placement.

\- Cancellation restrictions based on order status.

\- API keys excluded from source control.



\## Project Goal



Twiggy Genie demonstrates how conversational AI and Model Context Protocol can work together to create an interactive food ordering experience with backend integration.



\*\*Developed for AccioJob India AI Open 2026 – Full Stack Developer Track.\*\*


