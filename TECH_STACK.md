# MendiCot Project - Tech Stack

This document outlines the complete technology stack used in the MendiCot project.

## Backend
*   **Language:** Python
*   **Web Framework:** **FastAPI** (for building robust and fast APIs)
*   **Server:** **Uvicorn** (ASGI server)
*   **Real-time Communication:** **WebSockets** (for real-time multiplayer game logic and state synchronization)
*   **Data Validation & Serialization:** **Pydantic**
*   **Database ORM:** **SQLAlchemy**
*   **Database:** **PostgreSQL** (interfaced via `psycopg`)
*   **In-Memory Store/Cache:** **Redis** (useful for session management or fast volatile state)
*   **Database Migrations:** **Alembic**

## Frontend
*   **Core Structure:** **HTML5** (`index.html`)
*   **Styling:** **Vanilla CSS** (`index.css`)
*   **Logic:** **Vanilla JavaScript** (`js/` directory)
*   *Note: The frontend does not utilize heavy component-based frameworks (like React or Vue) or bundlers (like Webpack or Vite), relying on standard vanilla web technologies for a lightweight client.*

## Testing & Simulation
*   **Testing Framework:** **pytest**
*   **HTTP Client for Testing:** **httpx**
*   **Custom Simulation Scripts:** The project includes various custom Python scripts for robust testing of game logic, database stress, frontend behavior, and security:
    *   `run_db_stress_test.py`
    *   `run_frontend_simulation.py`
    *   `run_security_simulation.py`
    *   `run_simulation.py`
    *   `verify_deck.py`, `verify_phase2.py`, `verify_shuffle.py`

## Infrastructure & Deployment
*   **Containerization & Orchestration:** **Docker** and **Docker Compose** (`docker-compose.yml`), primarily used for managing local development dependencies like PostgreSQL and Redis.
