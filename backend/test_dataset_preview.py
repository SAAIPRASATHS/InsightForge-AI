import sys
from pathlib import Path
import pandas as pd
import numpy as np

# Ensure backend path is in sys.path
sys.path.insert(0, str(Path(__file__).parent))

from services.data_service import storage_service, data_analysis_service, detect_column_type

def test_type_detection_and_preview():
    print("\n=======================================================")
    print("      RUNNING DATASET PREVIEW & TYPE INFERENCE VERIFICATION")
    print("=======================================================\n")

    # 1. Create a realistic Superstore CSV sample in memory/disk
    sample_data = {
        "Order ID": ["CA-2023-152156", "CA-2023-138688", "US-2023-108966", "CA-2023-115812", "CA-2023-114412"],
        "Order Date": ["2023-11-08", "2023-11-12", "2023-10-11", "2023-06-09", "2023-04-15"],
        "Ship Date": ["2023-11-11", "2023-11-16", "2023-10-18", "2023-06-14", "2023-04-20"],
        "Customer Name": ["John Smith", "Claire Gute", "Brosina Hoffman", "Andrew Allen", "Irene Maddox"],
        "City": ["Henderson", "Los Angeles", "Fort Lauderdale", "Concord", "Seattle"],
        "State": ["Kentucky", "California", "Florida", "North Carolina", "Washington"],
        "Country": ["United States", "United States", "United States", "United States", "United States"],
        "Postal Code": [42420, 90036, 33311, 28027, 98103],
        "Region": ["South", "West", "South", "South", "West"],
        "Sales": [261.96, 731.94, 957.57, 22.36, 48.86],
        "Quantity": [2, 3, 5, 2, 7],
        "Discount": [0.0, 0.0, 0.2, 0.2, 0.0],
        "Profit": [41.91, 219.58, -383.03, 2.51, 14.16],
    }

    # Extend to 25 rows to test 20-sample extraction
    for k in sample_data.keys():
        sample_data[k] = sample_data[k] * 5

    df = pd.DataFrame(sample_data)
    temp_csv = Path(__file__).parent / "uploads" / "test_superstore.csv"
    temp_csv.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(temp_csv, index=False)

    print(f"Created sample dataset: {temp_csv} ({len(df)} rows × {len(df.columns)} cols)")

    # 2. Test storage_service.load_dataframe
    loaded_df = storage_service.load_dataframe(str(temp_csv), "csv")
    assert len(loaded_df) == 25, f"Expected 25 rows, got {len(loaded_df)}"

    # 3. Test data_analysis_service.profile_dataset
    profile = data_analysis_service.profile_dataset(loaded_df)
    cols_profile = profile["columns"]

    print("\n--- Detected Column Types ---")
    for col_name, info in cols_profile.items():
        print(f"  • {col_name:15s} -> Type: {info['type']:10s} (Raw dtype: {info['dtype']})")

    # Assertions for Step 3 & Step 8 rules:
    assert cols_profile["Order ID"]["type"] in ("Text", "Category"), f"Order ID was classified as {cols_profile['Order ID']['type']}"
    assert cols_profile["Customer Name"]["type"] in ("Text", "Category"), f"Customer Name was classified as {cols_profile['Customer Name']['type']}"
    assert cols_profile["City"]["type"] in ("Text", "Category"), f"City was classified as {cols_profile['City']['type']}"
    assert cols_profile["Country"]["type"] in ("Text", "Category"), f"Country was classified as {cols_profile['Country']['type']}"
    assert cols_profile["Order Date"]["type"] == "Date", f"Order Date was classified as {cols_profile['Order Date']['type']}"
    assert cols_profile["Sales"]["type"] in ("Decimal", "Integer"), f"Sales was classified as {cols_profile['Sales']['type']}"
    assert cols_profile["Profit"]["type"] in ("Decimal", "Integer"), f"Profit was classified as {cols_profile['Profit']['type']}"

    print("\n✅ All Column Type Inferences Passed Verification!")

    # 4. Test 20 sample records extraction
    samples = data_analysis_service.get_sample_data(loaded_df, 20)
    assert len(samples) == 20, f"Expected 20 sample rows, got {len(samples)}"
    assert "Order ID" in samples[0], "Order ID missing from sample record"
    assert samples[0]["Order ID"] == "CA-2023-152156", f"Sample value incorrect: {samples[0]['Order ID']}"

    print(f"\n✅ 20 Sample Records Extracted Successfully. First record: {samples[0]['Order ID']} - {samples[0]['Customer Name']}")

    # Clean up temp file
    if temp_csv.exists():
        temp_csv.unlink()

    print("\n=======================================================")
    print("      [SUCCESS] ALL VERIFICATION TESTS PASSED PERFECTLY")
    print("=======================================================\n")

if __name__ == "__main__":
    test_type_detection_and_preview()
