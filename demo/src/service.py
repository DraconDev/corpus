SERVICE_NAME = "demo-service"
SERVICE_PORT = 8081
RETRY_LIMIT = 3


def describe() -> str:
    return f"{SERVICE_NAME} listening on {SERVICE_PORT} with {RETRY_LIMIT} retries"
