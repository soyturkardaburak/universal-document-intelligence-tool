from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class Storage:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.files = root / "files"
        self.files.mkdir(parents=True, exist_ok=True)

    def document_dir(self, document_id: str) -> Path:
        path = self.files / document_id
        path.mkdir(parents=True, exist_ok=True)
        return path

    def original_path(self, document_id: str, extension: str) -> Path:
        suffix = extension if extension.startswith(".") else f".{extension}" if extension else ""
        return self.document_dir(document_id) / f"original{suffix}"

    def extracted_path(self, document_id: str) -> Path:
        return self.document_dir(document_id) / "extracted.json"

    def write_extracted(self, document_id: str, payload: dict[str, Any]) -> None:
        self.extracted_path(document_id).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def read_extracted(self, document_id: str) -> dict[str, Any]:
        path = self.extracted_path(document_id)
        if not path.exists():
            return {"text": "", "tables": [], "pages": []}
        return json.loads(path.read_text(encoding="utf-8"))

    def delete(self, document_id: str) -> None:
        directory = self.files / document_id
        if not directory.exists():
            return
        for child in directory.iterdir():
            child.unlink()
        directory.rmdir()
