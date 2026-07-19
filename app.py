from flask import Flask
import os

from extensions import db

def create_app():
    """Build and configure the Flask application (app factory pattern).

    Purpose:
        Creates the Flask app, wires up the SQLite database via
        ``extensions.db``, registers the ``bookings`` and ``rooms``
        blueprints, defines the ``/health`` route, and ensures all
        tables exist (creating them on first run).

    Args:
        None.

    Returns:
        flask.Flask: A fully configured Flask application instance,
        ready to serve requests via ``app.run()`` or a WSGI server.

    Examples:
        Example 1 - build the app directly::

            from app import create_app
            app = create_app()
            app.run(debug=True)

        Example 2 - build the app for testing with Flask's test client::

            from app import create_app
            app = create_app()
            client = app.test_client()
            response = client.get('/health')

        Browser:
            Not applicable - this is a Python factory function, not an
            HTTP route.

        cURL:
            Not applicable - this is a Python factory function, not an
            HTTP route.
    """
    app = Flask(__name__)
    base_dir = os.path.abspath(os.path.dirname(__file__))
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(base_dir, 'db', 'bookings.db')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['SECRET_KEY'] = 'workshop-secret-key'

    db.init_app(app)

    from routes.bookings import bookings_bp
    from routes.rooms import rooms_bp
    app.register_blueprint(bookings_bp)
    app.register_blueprint(rooms_bp)

    @app.route('/health')
    def health():
        """Report service liveness.

        Purpose:
            A simple, dependency-free endpoint for load balancers,
            uptime monitors, or manual checks to confirm the API process
            is up and responding.

        Args:
            None.

        Returns:
            dict: ``{'status': 'ok', 'service': 'conference-room-booking'}``,
            auto-serialized to JSON by Flask with HTTP 200.

        Examples:
            Example 1 - check the service is alive::

                GET /health

            Example 2 - use in a shell health-check script::

                curl -sf http://127.0.0.1:5000/health || echo "service is down"

            Browser:
                http://127.0.0.1:5000/health

            cURL:
                curl http://127.0.0.1:5000/health
        """
        return {'status': 'ok', 'service': 'conference-room-booking'}

    with app.app_context():
        db.create_all()

    return app

app = create_app()

if __name__ == '__main__':
    app.run(debug=True)
