from pathlib import Path

from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.storage import Storage
from app.models import Base, make_engine


class AppState:
    def __init__(self) -> None:
        settings = get_settings()
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        db_url = f"sqlite:///{(settings.data_dir / 'udit.db').as_posix()}"
        self.engine, self.SessionLocal = make_engine(db_url)
        Base.metadata.create_all(self.engine)
        self.storage = Storage(settings.data_dir)

    def db(self) -> Session:
        return self.SessionLocal()
