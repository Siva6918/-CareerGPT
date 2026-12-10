"""CareerGPT Flask application factory."""

from __future__ import annotations

from flask import Flask

from .config import Config
from .errors import register_error_handlers
from .extensions import configure_jwt_callbacks, cors, init_db, jwt, socketio


def create_app(config_overrides: dict | None = None) -> Flask:
    app = Flask(__name__)
    cfg = Config()
    app.config.from_object(cfg)
    if config_overrides:
        app.config.update(config_overrides)

    cors.init_app(
        app,
        resources={r"/api/*": {"origins": app.config.get("CORS_ORIGIN", "*")}},
        supports_credentials=True,
    )
    jwt.init_app(app)
    configure_jwt_callbacks()
    init_db(app)
    socketio.init_app(
        app,
        cors_allowed_origins=app.config.get("CORS_ORIGIN", "*"),
        async_mode="threading",
    )

    register_error_handlers(app)

    from modules.auth.routes import auth_bp
    from modules.crs.routes import crs_bp
    from modules.health.routes import health_bp
    from modules.interview.routes import interview_bp, register_interview_socketio
    from modules.jobs.routes import jobs_bp
    from modules.mentor.routes import mentor_bp
    from modules.profile.routes import profile_bp
    from modules.resume.routes import resume_bp
    from modules.roles.routes import roles_bp
    from modules.skillgap.routes import skillgap_bp

    app.register_blueprint(health_bp, url_prefix="/api")
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(profile_bp, url_prefix="/api")
    app.register_blueprint(roles_bp, url_prefix="/api")
    app.register_blueprint(resume_bp, url_prefix="/api/resume")
    app.register_blueprint(jobs_bp, url_prefix="/api/jobs")
    app.register_blueprint(skillgap_bp, url_prefix="/api/skillgap")
    app.register_blueprint(interview_bp, url_prefix="/api/interview")
    app.register_blueprint(crs_bp, url_prefix="/api")
    app.register_blueprint(mentor_bp, url_prefix="/api/mentor")

    register_interview_socketio(socketio)

    if not app.config.get("TESTING"):
        try:
            from modules.jobs.engine import get_jobs_index
            from modules.skills.mapper import get_skills_mapper

            get_skills_mapper(app.config.get("MODELS_DIR")).warm_up()
            get_jobs_index(app.config.get("MODELS_DIR")).warm_up()
        except Exception:
            pass

    return app
