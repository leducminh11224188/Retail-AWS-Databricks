import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace


def load_validator():
    fake_boto3 = SimpleNamespace(
        client=lambda _service: SimpleNamespace()
    )
    sys.modules["boto3"] = fake_boto3
    path = Path(__file__).parents[1] / "infrastructure" / "lambda" / "file_validator.py"
    spec = importlib.util.spec_from_file_location("file_validator", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["file_validator"] = module
    spec.loader.exec_module(module)
    return module


def test_invalid_filename_is_rejected_without_s3_read(monkeypatch):
    module = load_validator()
    monkeypatch.setattr(module, "s3", SimpleNamespace())
    reasons = module.validate("bucket", "landing/bad.txt", 100)
    assert any("invalid filename" in reason for reason in reasons)


def test_valid_sales_header_is_accepted(monkeypatch):
    module = load_validator()
    content = ",".join(sorted(module.SALES_COLUMNS)).encode()
    fake_s3 = SimpleNamespace(
        get_object=lambda **_: {"Body": SimpleNamespace(read=lambda: content)}
    )
    monkeypatch.setattr(module, "s3", fake_s3)
    assert module.validate(
        "bucket", "landing/sales/sales_20240101.csv", len(content)
    ) == []


def test_missing_dimension_column_is_rejected(monkeypatch):
    module = load_validator()
    content = b"store_id,store_name"
    fake_s3 = SimpleNamespace(
        get_object=lambda **_: {"Body": SimpleNamespace(read=lambda: content)}
    )
    monkeypatch.setattr(module, "s3", fake_s3)
    reasons = module.validate(
        "bucket", "landing/dimensions/stores.csv", len(content)
    )
    assert reasons == ["missing columns: region"]
