#!/usr/bin/env python3
"""Create an initial API key for testing / bootstrap."""

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db.session import _get_session_factory, init_db
from app.schemas.api_key import APIKeyCreate
from app.services.api_key_service import APIKeyService


async def main(name: str, scopes: list[str]) -> None:
    await init_db()
    factory = _get_session_factory()
    async with factory() as session:
        svc = APIKeyService(session)
        data = APIKeyCreate(name=name, scopes=scopes)
        model, plain_key = await svc.create_key(data, created_by="bootstrap")
        print("\n" + "=" * 60)
        print(f"  API Key created: {model.name}")
        print(f"  ID:             {model.id}")
        print(f"  Prefix:         {model.key_prefix}")
        print(f"  Scopes:         {model.scopes}")
        print(f"\n  ⚠️  PLAIN KEY (save this — shown only once):")
        print(f"  {plain_key}")
        print("=" * 60 + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", default="Bootstrap Key")
    parser.add_argument("--scopes", nargs="*", default=["openai", "anthropic", "fireworks"])
    args = parser.parse_args()
    asyncio.run(main(args.name, args.scopes))
