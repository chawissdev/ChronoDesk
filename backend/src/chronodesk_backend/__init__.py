"""ChronoDesk backend."""


def main() -> None:
    """Run the API server for local development."""
    import uvicorn

    uvicorn.run("chronodesk_backend.main:app", host="127.0.0.1", port=8000, reload=True)
