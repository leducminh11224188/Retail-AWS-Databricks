from __future__ import annotations

import csv
import io
import json
import os
import re
import urllib.parse

import boto3

s3 = boto3.client("s3")
LANDING_PREFIX = os.getenv("LANDING_PREFIX", "landing/")
REJECTED_PREFIX = os.getenv("REJECTED_PREFIX", "rejected/")
MAX_FILE_BYTES = int(os.getenv("MAX_FILE_BYTES", "104857600"))
SALES_COLUMNS = {
    "transaction_id", "transaction_timestamp", "store_id", "product_id",
    "sales_quantity", "inventory_quantity", "unit_price", "discount",
    "promotion_flag",
}
REFERENCE_SCHEMAS = {
    "stores.csv": {"store_id", "store_name", "region"},
    "products.csv": {"product_id", "product_name", "category", "base_price"},
}
SALES_NAME = re.compile(r"^sales_\d{8}\.(csv|json)$")


def _read_columns(bucket: str, key: str, extension: str) -> set[str]:
    response = s3.get_object(Bucket=bucket, Key=key, Range="bytes=0-65535")
    content = response["Body"].read().decode("utf-8-sig")
    if extension == "csv":
        return set(next(csv.reader(io.StringIO(content)), []))
    first_record = next((line for line in content.splitlines() if line.strip()), "{}")
    value = json.loads(first_record)
    if not isinstance(value, dict):
        raise ValueError("JSON record must be an object")
    return set(value)


def validate(bucket: str, key: str, size: int) -> list[str]:
    filename = key.rsplit("/", 1)[-1]
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    is_sales = bool(SALES_NAME.fullmatch(filename))
    expected = SALES_COLUMNS if is_sales else REFERENCE_SCHEMAS.get(filename)
    reasons: list[str] = []
    if expected is None:
        reasons.append(
            "invalid filename; expected sales_YYYYMMDD.csv/.json, stores.csv, or products.csv"
        )
    if size <= 0 or size > MAX_FILE_BYTES:
        reasons.append(f"file size must be between 1 and {MAX_FILE_BYTES} bytes")
    if not reasons:
        try:
            missing = expected - _read_columns(bucket, key, extension)
            if missing:
                reasons.append(f"missing columns: {','.join(sorted(missing))}")
        except Exception as error:
            reasons.append(f"unreadable content: {type(error).__name__}")
    return reasons


def _reject(bucket: str, key: str, reasons: list[str]) -> None:
    relative_key = key[len(LANDING_PREFIX):] if key.startswith(LANDING_PREFIX) else key
    destination = f"{REJECTED_PREFIX}{relative_key}"
    s3.copy_object(
        Bucket=bucket,
        Key=destination,
        CopySource={"Bucket": bucket, "Key": key},
        MetadataDirective="REPLACE",
        Metadata={
            "validation-status": "rejected",
            "validation-reason": " | ".join(reasons)[:1900],
        },
    )
    s3.delete_object(Bucket=bucket, Key=key)


def _accept(bucket: str, key: str) -> None:
    s3.put_object_tagging(
        Bucket=bucket,
        Key=key,
        Tagging={"TagSet": [{"Key": "validation-status", "Value": "accepted"}]},
    )


def handler(event: dict, _context: object) -> dict:
    accepted = rejected = 0
    for record in event.get("Records", []):
        bucket = record["s3"]["bucket"]["name"]
        key = urllib.parse.unquote_plus(record["s3"]["object"]["key"])
        if not key.startswith(LANDING_PREFIX):
            continue
        reasons = validate(bucket, key, int(record["s3"]["object"].get("size", 0)))
        if reasons:
            _reject(bucket, key, reasons)
            rejected += 1
        else:
            _accept(bucket, key)
            accepted += 1
    result = {"accepted": accepted, "rejected": rejected}
    print(json.dumps(result))
    return result
