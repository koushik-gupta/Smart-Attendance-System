# run.py
from app import create_app
from dotenv import load_dotenv # Import the library

# Load environment variables from .env file before creating the app
load_dotenv()

# Create the Flask app instance
app = create_app()

if __name__ == "__main__":
    # Run the app in debug mode (for development)
    # By changing host to "0.0.0.0", the server is now accessible 
    # from any device on the same network, not just your computer.
    app.run(debug=True, host="0.0.0.0", port=5000)
