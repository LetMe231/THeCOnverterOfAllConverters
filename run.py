"""
The Converter of All Converters — Application Entry Point.

Starts the Flask development server. For production, use a WSGI server
such as Gunicorn or Waitress instead of running this file directly.
"""

from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
