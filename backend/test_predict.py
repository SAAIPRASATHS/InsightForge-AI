import asyncio
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from core.database import AsyncSessionLocal
from sqlalchemy import select
from models.ml_model import MLModel
from services.ml_service import ml_service

async def test_predict():
    async with AsyncSessionLocal() as db:
        # Get the most recently trained model
        result = await db.execute(
            select(MLModel)
            .order_by(MLModel.created_at.desc())
            .limit(1)
        )
        model = result.scalar_one_or_none()
        
        if not model:
            print("No models found in database.")
            return

        print(f"Testing real-time prediction for model {model.id} ({model.name})...")
        
        # We need a sample row. We can just pass some dummy data.
        # Since the new Pipeline handles missing values natively (median/constant),
        # even an empty dictionary or a partial dictionary will work!
        sample_features = {
            "Region": "North America",
            "Product_Category": "Electronics",
            "Price": 120.5,
            # Let the pipeline impute the rest!
        }
        
        try:
            prediction = ml_service.predict(model.model_path, sample_features, model.feature_columns)
            print("Success! Prediction:", prediction)
        except Exception as e:
            print("Failed!", e)

if __name__ == "__main__":
    asyncio.run(test_predict())
