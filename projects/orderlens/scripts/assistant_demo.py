"""기존 DB와 키를 사용하지 않는 합성 주문 전용 데모 서버입니다."""

import secrets
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn
from sqlalchemy.orm import Session

from orderlens.config import Settings
from orderlens.db import make_engine
from orderlens.ingestion import ingest
from orderlens.main import create_app
from orderlens.migrations import upgrade_database
from scripts.generate_demo import generate_rows


def demo_app(directory: Path):
    settings = Settings(
        database_url=f"sqlite:///{directory / 'demo.db'}",
        api_key=secrets.token_hex(32),
        read_only_api_key="orderlens-synthetic-reader",
    )
    upgrade_database(settings.database_url)
    engine = make_engine(settings.database_url)
    try:
        with Session(engine) as session:
            ingest(session, generate_rows())
    finally:
        engine.dispose()
    app = create_app(settings)
    app.state.synthetic_demo = True
    return app


if __name__ == "__main__":
    with TemporaryDirectory(prefix="orderlens-assistant-") as directory:
        app = demo_app(Path(directory))
        print("합성 주문으로 시작합니다. http://127.0.0.1:8017/assistant", flush=True)
        uvicorn.run(app, host="127.0.0.1", port=8017)
