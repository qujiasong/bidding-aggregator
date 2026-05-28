import functools
from flask import request, redirect, url_for, session
from app.config import Config


def check_auth(username, password):
    return username == Config.WEB_USERNAME and password == Config.WEB_PASSWORD


def requires_auth(f):
    @functools.wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("web.login", next=request.path))
        return f(*args, **kwargs)
    return decorated
