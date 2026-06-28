"""Запись сырья в MinIO в формате Parquet (Hive-партиции dt=YYYY-MM-DD)."""
import io
import uuid
from datetime import datetime, timezone

import boto3
import pyarrow as pa
import pyarrow.parquet as pq
from botocore.client import Config

import config

_s3 = None


def s3():
    global _s3
    if _s3 is None:
        _s3 = boto3.client(
            "s3",
            endpoint_url=config.MINIO_ENDPOINT,
            aws_access_key_id=config.MINIO_USER,
            aws_secret_access_key=config.MINIO_PASSWORD,
            config=Config(signature_version="s3v4"),
            region_name="us-east-1",
        )
    return _s3


def write_records(dataset: str, records: list[dict]) -> str | None:
    """Пишет список словарей в s3://bucket/raw/<dataset>/dt=.../part-*.parquet."""
    if not records:
        return None
    dt = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    table = pa.Table.from_pylist(records)
    buf = io.BytesIO()
    pq.write_table(table, buf, compression="snappy")
    key = f"raw/{dataset}/dt={dt}/part-{uuid.uuid4().hex}.parquet"
    s3().put_object(Bucket=config.MINIO_BUCKET, Body=buf.getvalue(), Key=key)
    print(f"[storage] -> s3://{config.MINIO_BUCKET}/{key} ({len(records)} строк)")
    return key
