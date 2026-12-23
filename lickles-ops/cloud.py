"""Private S3 storage, used only when LICKLES_S3_BUCKET is set (on AWS).

The three workbooks live in the bucket under real/, never in the container image.
Files the robot downloads and its saved login are copied there too. Every call is
best effort: if S3 cannot be reached the app keeps working from local files.
"""
from __future__ import annotations

import os
from pathlib import Path

BUCKET = os.environ.get("LICKLES_S3_BUCKET", "")


def pull(prefix: str, folder: Path) -> list[str]:
    """Downloads every object under prefix/ into folder. Returns the names fetched."""
    if not BUCKET:
        return []
    import boto3
    s3 = boto3.client("s3")
    folder.mkdir(parents=True, exist_ok=True)
    got = []
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=BUCKET, Prefix=prefix.rstrip("/") + "/"):
        for obj in page.get("Contents", []):
            name = obj["Key"].rsplit("/", 1)[-1]
            if name:
                s3.download_file(BUCKET, obj["Key"], str(folder / name))
                got.append(name)
    return got


def push(path: Path, prefix: str) -> bool:
    """Copies one local file to prefix/name in the bucket, encrypted at rest."""
    if not BUCKET:
        return False
    try:
        import boto3
        boto3.client("s3").upload_file(str(path), BUCKET, f"{prefix.rstrip('/')}/{path.name}",
                                       ExtraArgs={"ServerSideEncryption": "AES256"})
        return True
    except Exception as e:
        print(f"S3 copy of {path.name} skipped: {type(e).__name__}")
        return False
