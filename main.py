import logging
import os

from flask import Flask
from routes import api

LOGGER_LEVEL = os.getenv(
    "LOGGER_LEVEL", "INFO"
)  # Available levels: {NOTSET, DEBUG, INFO, WARNING, ERROR, CRITICAL}

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.register_blueprint(api)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
