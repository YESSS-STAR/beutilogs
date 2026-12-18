"""Run with flask --app examples/flask_app run after installing Flask."""
from flask import Flask
from werkzeug.exceptions import HTTPException

import beutilogs

app = Flask(__name__)


@app.get("/")
def demo():
    raise ValueError("Example failure")


@app.errorhandler(Exception)
def handle_error(exc):
    if isinstance(exc, HTTPException):
        return exc
    beutilogs.log(exc, "beutilogs.jsonl", console=False)
    return {"error": "Internal server error"}, 500
