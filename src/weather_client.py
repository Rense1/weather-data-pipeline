import os
import logging
from datetime import datetime, timezone
from typing import Optional

import requests

logger = logging.getLogger(__name__)

OPENWEATHER_BASE_URL = "https://api.openweathermap.org/data/2.5/weather"


class WeatherClientError(Exception):
    pass


class WeatherClient:
    def __init__(self):
        self.api_key = os.environ["OPENWEATHER_API_KEY"]

    def fetch(self, city: str) -> dict:
        """Fetch current weather for a city and return a normalized record."""
        try:
            response = requests.get(
                OPENWEATHER_BASE_URL,
                params={"q": city, "appid": self.api_key, "units": "metric"},
                timeout=10,
            )
            response.raise_for_status()
        except requests.RequestException as e:
            raise WeatherClientError(f"Failed to fetch weather for {city}: {e}") from e

        return self._parse(city, response.json())

    def fetch_all(self, cities: list[str]) -> list[dict]:
        """Fetch weather for multiple cities, skipping failed ones."""
        records = []
        for city in cities:
            try:
                records.append(self.fetch(city))
                logger.info("Fetched weather for %s", city)
            except WeatherClientError as e:
                logger.error(e)
        return records

    @staticmethod
    def _parse(city: str, data: dict) -> dict:
        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "city": city,
            "temp": data["main"]["temp"],
            "humidity": data["main"]["humidity"],
            "weather": data["weather"][0]["description"],
        }
