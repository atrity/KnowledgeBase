"""One-off/idempotent: allow anonymous downloads from the uploads bucket.

Remote MinIO buckets don't get the `mc anonymous set download` treatment that
docker-compose applies locally, so uploaded images 403 without this policy.
"""
import json

from app.config import get_settings
from app.services.storage import _s3_client


def main() -> None:
    settings = get_settings()
    policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Principal": {"AWS": ["*"]},
                "Action": ["s3:GetObject"],
                "Resource": [f"arn:aws:s3:::{settings.s3_bucket}/*"],
            }
        ],
    }
    _s3_client().put_bucket_policy(Bucket=settings.s3_bucket, Policy=json.dumps(policy))
    print(f"Applied anonymous-download policy to bucket {settings.s3_bucket!r}")


if __name__ == "__main__":
    main()
