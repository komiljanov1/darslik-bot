from __future__ import annotations

import asyncio
import json

from app.core.database import async_session_factory
from app.services.backup_service import create_json_backup


async def main() -> None:
    async with async_session_factory() as session:
        info = await create_json_backup(session)
        print(json.dumps(info, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
