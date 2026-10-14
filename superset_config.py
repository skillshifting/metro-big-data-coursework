"""Local Superset settings; credentials are supplied through environment variables."""
import os

MAPBOX_API_KEY = os.environ.get("MAPBOX_API_KEY", "")
