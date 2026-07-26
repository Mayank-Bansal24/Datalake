import os

# Required in Superset 4.x — must be a long random string
SECRET_KEY = os.environ.get(
    "SUPERSET_SECRET_KEY",
    "datalake_superset_secret_key_2025_secure_key!",
)

# Persist metadata (users, dashboards, connections) in the shared volume
SQLALCHEMY_DATABASE_URI = "sqlite:////app/superset_home/superset.db"

# Disable CSRF for local dev convenience
WTF_CSRF_ENABLED = False

# Allow all origins in local dev
ENABLE_CORS = True
HTTP_HEADERS = {"X-Frame-Options": "SAMEORIGIN"}
