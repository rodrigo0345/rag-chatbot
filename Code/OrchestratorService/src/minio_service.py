import os
import io
import uuid
import logging
from minio import Minio
from minio.error import S3Error
from typing import Optional

log = logging.getLogger(__name__)


class MinioService:
    _instance: Optional['MinioService'] = None
    _client: Optional[Minio] = None

    def __init__(self, logger):
        """
        Initializes the Minio client.
        Credentials and endpoint are read from environment variables.
        """
        self.logger = logger
        if MinioService._client:
            return  # Already initialized

        try:
            self.bucket_name = os.environ['MINIO_BUCKET']
            MinioService._client = Minio(
                os.environ['MINIO_ENDPOINT'],
                access_key=os.environ['MINIO_ACCESS_KEY'],
                secret_key=os.environ['MINIO_SECRET_KEY'],
                secure=os.environ.get('MINIO_SECURE', 'true').lower() == 'true'
            )
            self.logger.info("Minio client initialized with endpoint: ", os.environ['MINIO_ENDPOINT'], " and bucket: ", self.bucket_name)
            # Ensure the bucket exists
            self._ensure_bucket_exists()
        except KeyError as e:
            log.error(f"Missing MinIO environment variable: {e}")
            raise
        except Exception as e:
            log.error(f"Failed to initialize Minio client: {e}")
            raise

    def _ensure_bucket_exists(self):
        """Checks if the bucket exists, creates it if not."""
        try:
            if not self._client.bucket_exists(self.bucket_name):
                log.info(f"Creating MinIO bucket: {self.bucket_name}")
                self._client.make_bucket(self.bucket_name)
            else:
                log.info(f"MinIO bucket '{self.bucket_name}' already exists.")
        except S3Error as e:
            log.error(f"Error checking/creating MinIO bucket: {e}")
            raise

    def upload_file(self, file_data: bytes, original_filename: str, content_type: str) -> str:
        """
        Uploads file data (as bytes) to MinIO.

        :param file_data: The raw bytes of the file.
        :param original_filename: The original name of the file (for extension).
        :param content_type: The MIME type of the file (e.g., 'image/png').
        :return: The unique object name (path) of the file in MinIO.
        """
        try:
            # Create a unique object name to prevent collisions
            # Using a UUID and preserving the original filename for clarity
            object_name = f"uploads/{uuid.uuid4()}/{original_filename}"

            # Wrap bytes in a file-like object
            file_stream = io.BytesIO(file_data)
            file_length = len(file_data)

            log.info(f"Uploading to MinIO: bucket='{self.bucket_name}', object='{object_name}', size={file_length}")

            self._client.put_object(
                bucket_name=self.bucket_name,
                object_name=object_name,
                data=file_stream,
                length=file_length,
                content_type=content_type
            )

            log.info(f"Successfully uploaded: {object_name}")
            return object_name  # Or return a full URL if you prefer

        except S3Error as e:
            log.error(f"MinIO upload failed: {e}")
            raise

    @classmethod
    def get(cls) -> 'MinioService':
        """Singleton getter for the MinioService."""
        if cls._instance is None:
            cls._instance = MinioService()
        return cls._instance