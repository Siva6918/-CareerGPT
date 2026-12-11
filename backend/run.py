"""Entry point for running the CareerGPT Flask + SocketIO server."""

from __future__ import annotations

from app import create_app
from app.extensions import socketio

app = create_app()

if __name__ == "__main__":
    port = int(app.config.get("PORT", 5000))
    debug = app.config.get("FLASK_ENV", "development") == "development"
    socketio.run(app, host="0.0.0.0", port=port, debug=debug, use_reloader=False, allow_unsafe_werkzeug=True)
