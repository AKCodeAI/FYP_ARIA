__version__ = "0.3.0"


def main() -> None:
    print(
        f"ARIA {__version__} — smart research assistant.\n"
        "Run the API with: uvicorn app.main:app --app-dir backend --reload\n"
        "Run the UI with:  streamlit run frontend/app.py"
    )
