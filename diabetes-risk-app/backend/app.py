import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from flask import Flask, jsonify
from flask_cors import CORS
from config import Config
from extensions import db, jwt


def create_app(overrides=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if overrides:
        app.config.update(overrides)
    CORS(app, origins=app.config["CORS_ORIGINS"])
    db.init_app(app)
    jwt.init_app(app)

    from routes import auth, patient, doctor, admin, reports
    for m in (auth, patient, doctor, admin, reports):
        app.register_blueprint(m.bp)

    @app.get("/api/health")
    def health():
        return jsonify(status="ok")

    @app.after_request
    def headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.errorhandler(404)
    def e404(_): return jsonify(error="not_found"), 404

    @app.errorhandler(405)
    def e405(_): return jsonify(error="method_not_allowed"), 405

    @app.errorhandler(500)
    def e500(_): return jsonify(error="server_error"), 500

    @jwt.unauthorized_loader
    def no_token(_): return jsonify(error="unauthorized"), 401

    @jwt.invalid_token_loader
    def bad_token(_): return jsonify(error="invalid_token"), 401

    @jwt.expired_token_loader
    def expired(_h, _p): return jsonify(error="token_expired"), 401

    with app.app_context():
        import ml_service
        try:
            db.create_all()          # no-op for tables already created by schema.sql
            ml_service.init_model(app)
        except Exception as e:       # DB not reachable yet: API still starts, errors are visible in log
            app.logger.error("Startup init failed: %s", e)
    return app


if __name__ == "__main__":
    create_app().run(port=5000, debug=os.getenv("FLASK_ENV") == "development")
