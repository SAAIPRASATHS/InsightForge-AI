import asyncio
import sys
import os

# Add backend directory to sys.path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from core.database import AsyncSessionLocal
from api.routers.ml import run_automl
from sqlalchemy import select
from models.project import Dataset

async def main():
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Dataset).where(Dataset.id == 1))
        dataset = result.scalar_one_or_none()
        
        if dataset:
            print(f"Found dataset {dataset.name}, starting AutoML training for target column 'Sales'...")
            await run_automl(
                dataset_id=dataset.id,
                project_id=dataset.project_id,
                file_path=dataset.file_path,
                file_type=dataset.file_type,
                target_column="Sales",
                task_type="regression",
                feature_columns=None,
                test_size=0.2
            )
            print("AutoML training finished successfully!")
        else:
            print("Dataset not found!")

if __name__ == "__main__":
    asyncio.run(main())
