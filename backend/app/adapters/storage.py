"""S3-compatible file storage adapter for receipts and report cards (SRS NFR-9).

Supports MinIO (development) and AWS S3 (production).
"""

import io
import os
import logging
from typing import Optional, Tuple
from botocore.client import Config
from botocore.exceptions import ClientError
import boto3

logger = logging.getLogger(__name__)


class StorageAdapter:
    """S3-compatible storage adapter for file upload/download."""

    def __init__(
        self,
        bucket_name: str,
        endpoint_url: Optional[str] = None,
        aws_access_key_id: Optional[str] = None,
        aws_secret_access_key: Optional[str] = None,
        region_name: str = "us-east-1",
        use_ssl: bool = True,
    ):
        self.bucket_name = bucket_name
        self.endpoint_url = endpoint_url
        self.aws_access_key_id = aws_access_key_id
        self.aws_secret_access_key = aws_secret_access_key
        self.region_name = region_name
        self.use_ssl = use_ssl

        self.s3_client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=aws_access_key_id,
            aws_secret_access_key=aws_secret_access_key,
            region_name=region_name,
            use_ssl=use_ssl,
            config=Config(
                retries={"max_attempts": 3},
                connect_timeout=10,
                read_timeout=10,
            ),
        )

    def upload_file(
        self,
        file_data: bytes,
        object_key: str,
        content_type: str = "application/pdf",
    ) -> str:
        """Upload a file to S3 and return the object key.

        Args:
            file_data: File content as bytes
            object_key: S3 object key (path)
            content_type: MIME type

        Returns:
            Object key
        """
        try:
            self.s3_client.put_object(
                Bucket=self.bucket_name,
                Key=object_key,
                Body=file_data,
                ContentType=content_type,
            )
            logger.info(f"Uploaded {object_key} to {self.bucket_name}")
            return object_key
        except Exception as e:
            logger.error(f"Failed to upload {object_key}: {e}")
            raise

    def generate_presigned_url(
        self,
        object_key: str,
        expiration: int = 3600,
    ) -> Optional[str]:
        """Generate a presigned URL for downloading an object.

        Args:
            object_key: S3 object key
            expiration: URL expiration in seconds (default 1 hour)

        Returns:
            Presigned URL string or None if failed
        """
        try:
            url = self.s3_client.generate_presigned_url(
                "get_object",
                Params={
                    "Bucket": self.bucket_name,
                    "Key": object_key,
                },
                ExpiresIn=expiration,
            )
            return url
        except Exception as e:
            logger.error(f"Failed to generate presigned URL for {object_key}: {e}")
            return None

    def delete_file(self, object_key: str) -> bool:
        """Delete a file from S3.

        Args:
            object_key: S3 object key

        Returns:
            True if successful
        """
        try:
            self.s3_client.delete_object(
                Bucket=self.bucket_name,
                Key=object_key,
            )
            return True
        except Exception as e:
            logger.error(f"Failed to delete {object_key}: {e}")
            return False

    def file_exists(self, object_key: str) -> bool:
        """Check if an object exists in S3.

        Args:
            object_key: S3 object key

        Returns:
            True if object exists
        """
        try:
            self.s3_client.head_object(
                Bucket=self.bucket_name,
                Key=object_key,
            )
            return True
        except ClientError as e:
            if e.response["Error"]["Code"] == "404":
                return False
            raise
