# EvacGuard — Smart Disaster Evacuation System 🛡️

EvacGuard is a real-time, AI-powered disaster response and evacuation platform. It integrates live OpenStreetMap data, a trained Machine Learning classifier, and dynamic pathfinding to guide users to safety during emergencies like fires, floods, and earthquakes.

## 🚀 Key Features

-   **🤖 AI Incident Detection**: Uses a trained **TF-IDF + Multinomial Naive Bayes** model to classify disaster reports from natural language text with high confidence.
-   **🗺️ Real-World Map Integration**: Dynamically pulls live street networks and emergency infrastructure (hospitals, schools, etc.) from **OpenStreetMap** using OSMnx.
-   **🚧 Road Blockage Simulation**: Interactive "Block Roads" mode allows users to simulate collapsed buildings or flooded streets.
-   **🔄 Dynamic Rerouting**: Real-time path recalculation using **A* (Risk-Aware)** and Dijkstra algorithms. If a road is blocked, the evacuation route automatically adjusts.
-   **🔥 Risk Propagation**: Simulates physical disaster physics using **Haversine** distance-based decay models.
-   **🏠 Shelter Discovery**: Automatically identifies the nearest safe emergency shelters based on real-time risk levels.

---

## 🛠️ Tech Stack

-   **Backend**: FastAPI (Python), NetworkX, OSMnx (OpenStreetMap API), Scikit-Learn (ML), SQLAlchemy.
-   **Frontend**: React, Leaflet (Map Visualization), Vite, Axios.
-   **Design**: Modern Dark Theme, Responsive Glassmorphism UI.

---

## 🏗️ Installation & Setup

### Prerequisites
- Python 3.11+
- Node.js 18+

### 1. Backend Setup
```bash
cd evac-system/backend
# Install dependencies
pip install -r requirements.txt
# Start the FastAPI server
uvicorn main:app --reload --port 8000
```

### 2. Frontend Setup
```bash
cd evac-system/frontend
# Install dependencies
npm install
# Start the development server
npm run dev
```

---

## 🕹️ How to Use

1.  **Select a Location**: Use the search bar to find any city. The system fetches real street data instantly.
2.  **Report a Disaster**: Type an incident (e.g., "Heavy street flooding on MKN Road") in the sidebar. The ML model will map the risk zones.
3.  **Find a Route**: Click on the map to set a **Start** point and a **Destination**. Watch the A* algorithm compute the safest path.
4.  **Simulate Blockages**: Click **"Block Roads on Map"** and tap on any road segment. The path will re-route in real-time.
5.  **Evacuate**: Follow the animated blue path to the nearest safe shelter.

---

Built with ❤️ for disaster resilience.
