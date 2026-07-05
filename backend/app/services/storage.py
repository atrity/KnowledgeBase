import uuid
import boto3
from app.config import get_settings


def _s3_client():
    settings = get_settings()
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        region_name=settings.s3_region,
    )


def upload_file(file_bytes: bytes, filename: str, content_type: str) -> str:
    settings = get_settings()
    key = f"{uuid.uuid4()}-{filename}"
    client = _s3_client()
    client.put_object(Bucket=settings.s3_bucket, Key=key, Body=file_bytes, ContentType=content_type)
    return f"{settings.s3_endpoint_url}/{settings.s3_bucket}/{key}"
