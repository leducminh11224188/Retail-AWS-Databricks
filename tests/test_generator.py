from datetime import date

import pandas as pd
import pytest

from retail_lakehouse.generator import GeneratorConfig, generate_dataset
from retail_lakehouse.schema import SALES_COLUMNS


def test_output_is_deterministic_and_partitioned(tmp_path):
    config = GeneratorConfig(
        start_date=date(2024, 2, 1),
        days=2,
        stores=2,
        products=9,
        seed=7,
        error_rate=0,
    )
    first = generate_dataset(tmp_path / "first", config)
    second = generate_dataset(tmp_path / "second", config)
    assert len(first) == 2
    assert "ingestion_date=2024-02-01" in first[0].as_posix()
    assert first[0].read_bytes() == second[0].read_bytes()
    assert list(pd.read_csv(first[0]).columns) == SALES_COLUMNS


def test_injected_data_contains_quality_failures(tmp_path):
    files = generate_dataset(
        tmp_path,
        GeneratorConfig(days=1, stores=3, products=30, seed=42, error_rate=0.2),
    )
    frame = pd.read_csv(files[0])
    assert (
        frame.product_id.isna().any()
        or (frame.sales_quantity < 0).any()
        or (frame.unit_price <= 0).any()
        or (frame.store_id == "UNKNOWN").any()
        or frame.transaction_id.duplicated().any()
    )


def test_invalid_config_is_rejected(tmp_path):
    with pytest.raises(ValueError):
        generate_dataset(tmp_path, GeneratorConfig(days=0))
