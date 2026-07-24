from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from retail_lakehouse.schema import SALES_COLUMNS


@dataclass(frozen=True)
class GeneratorConfig:
    start_date: date = date(2024, 1, 1)
    days: int = 60
    stores: int = 10
    products: int = 100
    seed: int = 42
    error_rate: float = 0.01


def _validate(config: GeneratorConfig) -> None:
    if min(config.days, config.stores, config.products) < 1:
        raise ValueError("days, stores, and products must be positive")
    if not 0 <= config.error_rate <= 0.2:
        raise ValueError("error_rate must be between 0 and 0.2")


def _dimensions(config: GeneratorConfig) -> tuple[pd.DataFrame, pd.DataFrame]:
    stores = pd.DataFrame({
        "store_id": [f"S{i:03d}" for i in range(1, config.stores + 1)],
        "store_name": [f"Store {i}" for i in range(1, config.stores + 1)],
        "region": ["south" if i % 2 else "north" for i in range(1, config.stores + 1)],
    })
    products = pd.DataFrame({
        "product_id": [f"P{i:04d}" for i in range(1, config.products + 1)],
        "product_name": [f"Product {i}" for i in range(1, config.products + 1)],
        "category": [f"category_{(i - 1) % 8 + 1}" for i in range(1, config.products + 1)],
        "base_price": [round(2.5 + (i % 40) * 0.75, 2) for i in range(1, config.products + 1)],
    })
    return stores, products


def generate_dataset(output_dir: Path, config: GeneratorConfig) -> list[Path]:
    _validate(config)
    rng = np.random.default_rng(config.seed)
    stores, products = _dimensions(config)
    dimension_dir = output_dir / "dimensions"
    dimension_dir.mkdir(parents=True, exist_ok=True)
    stores.to_csv(dimension_dir / "stores.csv", index=False)
    products.to_csv(dimension_dir / "products.csv", index=False)

    store_ids = stores.store_id.to_numpy()
    product_ids = products.product_id.to_numpy()
    prices = products.set_index("product_id").base_price
    written: list[Path] = []

    for offset in range(config.days):
        current_date = config.start_date + timedelta(days=offset)
        weekend_multiplier = 1.25 if current_date.weekday() >= 5 else 1.0
        rows: list[dict[str, object]] = []
        for store_id in store_ids:
            active_products = rng.choice(
                product_ids, size=max(1, config.products // 3), replace=False
            )
            for product_id in active_products:
                promotion = bool(rng.random() < 0.12)
                discount = float(rng.choice([0.05, 0.1, 0.2])) if promotion else 0.0
                demand = max(
                    0, int(rng.poisson(5 * weekend_multiplier * (1.4 if promotion else 1)))
                )
                inventory = max(demand, int(rng.integers(10, 100)))
                timestamp = datetime.combine(
                    current_date, datetime.min.time(), tzinfo=timezone.utc
                ) + timedelta(hours=int(rng.integers(8, 21)))
                rows.append({
                    "transaction_id": (
                        f"{current_date:%Y%m%d}-{store_id}-{product_id}-{len(rows) + 1:05d}"
                    ),
                    "transaction_timestamp": timestamp.isoformat(),
                    "store_id": store_id,
                    "product_id": product_id,
                    "sales_quantity": demand,
                    "inventory_quantity": inventory - demand,
                    "unit_price": round(float(prices[product_id]) * (1 - discount), 2),
                    "discount": discount,
                    "promotion_flag": promotion,
                })

        frame = pd.DataFrame(rows, columns=SALES_COLUMNS)
        error_count = int(len(frame) * config.error_rate)
        if error_count:
            indices = rng.choice(frame.index, size=error_count, replace=False)
            for index, error_type in zip(indices, rng.integers(0, 5, size=error_count)):
                if error_type == 0:
                    frame.loc[index, "product_id"] = None
                elif error_type == 1:
                    frame.loc[index, "sales_quantity"] = -1
                elif error_type == 2:
                    frame.loc[index, "unit_price"] = 0
                elif error_type == 3:
                    frame.loc[index, "store_id"] = "UNKNOWN"
                else:
                    frame = pd.concat([frame, frame.loc[[index]]], ignore_index=True)

        target_dir = output_dir / "sales" / f"ingestion_date={current_date.isoformat()}"
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / f"sales_{current_date:%Y%m%d}.csv"
        frame.to_csv(target, index=False)
        written.append(target)
    return written


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate deterministic retail data")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--start-date", type=date.fromisoformat, default=date(2024, 1, 1))
    parser.add_argument("--days", type=int, default=60)
    parser.add_argument("--stores", type=int, default=10)
    parser.add_argument("--products", type=int, default=100)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--error-rate", type=float, default=0.01)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    files = generate_dataset(
        args.output_dir,
        GeneratorConfig(
            args.start_date, args.days, args.stores, args.products, args.seed, args.error_rate
        ),
    )
    print(f"Generated {len(files)} daily files in {args.output_dir}")


if __name__ == "__main__":
    main()
