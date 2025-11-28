🚀 Frontend Setup

Navigate to the frontend directory:

cd frontend


Install dependencies:

npm install


Start the development server:

npm run dev


The application will be available on the respective port shown in the terminal.

Once the backend is running (see below), update your frontend .env file:

NEXT_PUBLIC_API_URL=<your-backend-url>

🖥️ Backend Setup

Open the backend directory in PyCharm (or any IDE).

Create a virtual environment:

python -m venv venv


Activate the environment:

Windows

venv\Scripts\activate


macOS/Linux

source venv/bin/activate


Install required dependencies:

pip install -r requirements.txt


Create a .env file and add the required API keys.
You can either use the provided environment variables or directly paste the API keys.

Run the backend server (ex: FastAPI/Uvicorn):

uvicorn main:app --reload

📊 Features Overview
🔔 Automatic Alerts

The system generates automatic alerts based on available tool data.

These alerts are displayed on the Dashboard.

Users can acknowledge, review, or take action from the Alerts Panel.

💬 Chat Query Module

A fully working chat interface allows users to:

Ask domain-specific questions.

Receive intelligent, contextual responses.

Interact with backend tools and data processing systems.

📄 Sandbox Report Generation

On request, the system automatically generates sandbox reports.

These can be downloaded or viewed depending on the implementation.

📌 Alerts Dashboard

A dedicated dashboard for:

Viewing all generated alerts.

Checking statuses.

Performing necessary follow-up actions.

✅ Final Notes

Make sure both frontend and backend servers are running.

Ensure your .env files are correctly set up on both ends.

After backend is up, always confirm NEXT_PUBLIC_API_URL is correctly pointed to the backend.
