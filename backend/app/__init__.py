"""CareerGPT Flask application factory."""

from __future__ import annotations

import os
import threading

from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix

from .config import Config, validate_production_env
from .errors import register_error_handlers
from .extensions import configure_jwt_callbacks, cors, init_db, jwt, socketio

_WARMUP_LOCK = threading.Lock()
_WARMUP_STATUS: dict[str, str] = {
    "skills": "idle",
    "jobs": "idle",
    "emotion": "idle",
    "stt": "idle",
}


def get_app_warmup_status() -> dict[str, str]:
    with _WARMUP_LOCK:
        return dict(_WARMUP_STATUS)


def _set_warmup(key: str, val: str) -> None:
    with _WARMUP_LOCK:
        _WARMUP_STATUS[key] = val


def _run_background_warmup(models_dir: str | None) -> None:
    for key in ("skills", "jobs", "emotion", "stt"):
        _set_warmup(key, "loading")

    try:
        from modules.skills.mapper import get_skills_mapper

        get_skills_mapper(models_dir).warm_up()
        _set_warmup("skills", "ready")
    except Exception:
        _set_warmup("skills", "error")

    try:
        from modules.jobs.engine import get_jobs_index

        get_jobs_index(models_dir).warm_up()
        _set_warmup("jobs", "ready")
    except Exception:
        _set_warmup("jobs", "error")

    try:
        from modules.interview.emotion import get_emotion_predictor

        get_emotion_predictor(models_dir)
        _set_warmup("emotion", "ready")
    except Exception:
        _set_warmup("emotion", "error")

    try:
        from modules.interview import stt as interview_stt

        interview_stt.start_warmup()
        _set_warmup("stt", "ready")
    except Exception:
        _set_warmup("stt", "error")


def create_app(config_overrides: dict | None = None) -> Flask:
    app = Flask(__name__)
    cfg = Config()
    app.config.from_object(cfg)
    if config_overrides:
        app.config.update(config_overrides)

    if app.config.get("IS_PRODUCTION") and not app.config.get("TESTING"):
        validate_production_env()

    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)  # type: ignore[method-assign]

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

    if not app.config.get("TESTING") and os.getenv("DISABLE_WARMUP", "0") != "1":
        t = threading.Thread(
            target=_run_background_warmup,
            args=(app.config.get("MODELS_DIR"),),
            daemon=True,
            name="careergpt-warmup",
        )
        t.start()

    return app
