# Twiggy Genie – System Architecture

## 1. Project Overview

Twiggy Genie is an AI-powered food ordering platform that helps users discover restaurants, explore menus, manage carts, place orders and track order history through a conversational interface.

## 2. Technology Stack

- Frontend: Streamlit
- Backend: FastAPI
- AI Model: Google Gemini
- Tool Integration: Model Context Protocol (MCP)
- Programming Language: Python
- Communication: HTTP and Streamable HTTP

## 3. Architecture Components

### Frontend
The Streamlit frontend provides the user interface for authentication, AI chat, restaurant discovery, menu browsing, cart management and order tracking.

### AI Integration
Google Gemini understands natural-language user requests and generates conversational responses.

### MCP Server
The MCP server exposes backend functionality through tools such as restaurant search, menu retrieval, cart operations and order management.

### Backend
FastAPI handles API requests, authentication, restaurant operations, cart management and order processing.

### Data Management
The application manages user, restaurant, dish, cart and order information through its backend data models and storage.

## 4. Request Flow

1. The user enters a request through the Streamlit frontend.
2. The AI integration processes the user's message.
3. The appropriate MCP tool is selected when needed.
4. The MCP server communicates with the backend functionality.
5. The backend validates and processes the operation.
6. The result is returned and displayed in the frontend.

## 5. Main MCP Tools

- search_restaurants
- get_menu
- add_to_cart
- remove_from_cart
- view_cart
- preview_order
- place_order
- track_order
- cancel_order
- get_order_history

## 6. Main Features

- User registration and login
- Restaurant discovery
- Menu exploration
- Vegetarian filtering
- Cart management
- Order preview and confirmation
- Order history and tracking
- AI-powered conversational interaction
- MCP tool integration

## 7. Future Improvements

- Voice-based food ordering
- Group ordering
- Personalized recommendations
- Stronger dietary and allergen validation
- Improved error handling and testing
