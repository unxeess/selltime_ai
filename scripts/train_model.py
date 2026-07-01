import sys
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / ".env")

from app.services.training.pipeline import TrainPipeline

async def main():
    pipeline = TrainPipeline()
    result = await pipeline.run_training()
    print(result)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())