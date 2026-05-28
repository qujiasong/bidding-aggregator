import os
from flask import Blueprint

_dir = os.path.dirname(os.path.abspath(__file__))
bp = Blueprint(
    "web",
    __name__,
    template_folder=os.path.join(_dir, "templates"),
    static_folder=os.path.join(_dir, "static"),
)
