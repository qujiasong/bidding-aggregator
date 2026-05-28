import os
from flask import Flask
from app.config import Config
from app.models import init_db


def create_app(config=None):
    app = Flask(
        __name__,
        static_folder=os.path.join(os.path.dirname(os.path.abspath(__file__)), "web", "static"),
        static_url_path="/static",
    )
    app.config.from_object(Config)
    if config:
        app.config.update(config)

    init_db(app)

    from app.web.routes import bp as web_bp
    app.register_blueprint(web_bp)

    return app
