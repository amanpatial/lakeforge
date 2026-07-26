"""A thin, well-behaved wrapper around S3/MinIO object operations.

WHY a wrapper instead of calling boto3 directly everywhere:
  * One place decides how we upload (content types), check existence, and list.
  * `exists()` hides boto3's awkward "404 = ClientError" pattern behind a bool.
  * Tests and pipelines share identical semantics.

This is intentionally small. It is NOT a filesystem abstraction - object stores
are not filesystems (no real directories, no rename, no append). Treating them
like key/value blob stores, which is what they are, avoids a class of bugs.
"""

from __future__ import annotations

from pathlib import Path

from botocore.exceptions import ClientError

from data_platform.connections import get_s3_client


class ObjectStore:
    """Minimal key/value blob interface over an S3-compatible store."""

    def __init__(self, client=None) -> None:
        self._client = client or get_s3_client()

    def put_bytes(
        self, bucket: str, key: str, data: bytes, content_type: str = "application/octet-stream"
    ) -> str:
        """Upload raw bytes to `bucket/key`. Returns the key.

        Object stores overwrite by key, so re-uploading the same key is how we
        get idempotent, replace-in-place semantics for a given partition.
        """
        self._client.put_object(Bucket=bucket, Key=key, Body=data, ContentType=content_type)
        return key

    def put_file(
        self, bucket: str, key: str, path: str | Path, content_type: str | None = None
    ) -> str:
        """Upload a local file's bytes to `bucket/key`."""
        path = Path(path)
        data = path.read_bytes()
        return self.put_bytes(bucket, key, data, content_type or _guess_content_type(path))

    def get_bytes(self, bucket: str, key: str) -> bytes:
        """Download an object's bytes."""
        response = self._client.get_object(Bucket=bucket, Key=key)
        return response["Body"].read()

    def exists(self, bucket: str, key: str) -> bool:
        """True if the object exists. Wraps boto3's 404-as-exception behavior."""
        try:
            self._client.head_object(Bucket=bucket, Key=key)
            return True
        except ClientError as exc:
            if exc.response["Error"]["Code"] in ("404", "NoSuchKey", "NotFound"):
                return False
            raise

    def list_keys(self, bucket: str, prefix: str = "") -> list[str]:
        """List all object keys under a prefix (handles pagination)."""
        keys: list[str] = []
        paginator = self._client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
            for obj in page.get("Contents", []):
                keys.append(obj["Key"])
        return keys


def _guess_content_type(path: Path) -> str:
    return {
        ".json": "application/json",
        ".jsonl": "application/x-ndjson",
        ".csv": "text/csv",
        ".pdf": "application/pdf",
        ".txt": "text/plain",
        ".parquet": "application/vnd.apache.parquet",
    }.get(path.suffix.lower(), "application/octet-stream")
