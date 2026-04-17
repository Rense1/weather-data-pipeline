import logging
import os

from dotenv import load_dotenv
from flask import Flask, jsonify

load_dotenv()

from src.bq_client import BigQueryClient
from src.weather_client import WeatherClient

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
logger = logging.getLogger(__name__)

app = Flask(__name__)


def _get_cities() -> list[str]:
    raw = os.environ.get("TARGET_CITIES", "Tokyo")
    return [c.strip() for c in raw.split(",") if c.strip()]


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"}), 200


@app.route("/run", methods=["GET"])
def run():
    """Entry point for Cloud Scheduler. Fetches weather and writes to BigQuery."""
    try:
        cities = _get_cities()
        weather_client = WeatherClient()
        bq_client = BigQueryClient()

        bq_client.ensure_table()
        records = weather_client.fetch_all(cities)
        bq_client.insert_rows(records)

        return jsonify({"status": "success", "inserted": len(records)}), 200

    except Exception as e:
        logger.exception("Pipeline failed")
        return jsonify({"status": "error", "message": str(e)}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)
