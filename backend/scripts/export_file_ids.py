from __future__ import annotations

import asyncio
import json
from pathlib import Path

from app.core.database import async_session_factory
from app.services.content_service import export_video_file_ids


async def main() -> None:
    async with async_session_factory() as session:
        items = await export_video_file_ids(session)
        out_path = Path("video_file_ids_export.json")
        out_path.write_text(
            json.dumps([i.model_dump() for i in items], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"Eksport qilindi: {out_path.resolve()} ({len(items)} ta dars)")


if __name__ == "__main__":
    asyncio.run(main())
