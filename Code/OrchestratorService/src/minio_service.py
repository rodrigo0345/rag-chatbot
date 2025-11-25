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
        self.logger = logger
        if MinioService._client:
            return

        try:
            self.bucket_name = os.environ['MINIO_BUCKET']
            MinioService._client = Minio(
                os.environ['MINIO_ENDPOINT'],
                access_key=os.environ['MINIO_ACCESS_KEY'],
                secret_key=os.environ['MINIO_SECRET_KEY'],
                secure=os.environ.get('MINIO_SECURE', 'true').lower() == 'true'
            )
            # Fixed logger syntax (comma to f-string/formatted)
            self.logger.info(f"Minio client initialized with endpoint: {os.environ['MINIO_ENDPOINT']} and bucket: {self.bucket_name}")
            self._ensure_bucket_exists()
        except KeyError as e:
            log.error(f"Missing MinIO environment variable: {e}")
            raise
        except Exception as e:
            log.error(f"Failed to initialize Minio client: {e}")
            raise

    def _ensure_bucket_exists(self):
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
        try:
            object_name = f"uploads/{uuid.uuid4()}/{original_filename}"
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
            return object_name

        except S3Error as e:
            log.error(f"MinIO upload failed: {e}")
            raise

    def get_file(self, object_name: str):
        """
        Retrieves a file object from MinIO.
        Returns the MinIO response object (which acts as a stream).
        """
        try:
            return self._client.get_object(self.bucket_name, object_name)
        except S3Error as e:
            log.error(f"Failed to retrieve object {object_name}: {e}")
            raise

    @classmethod
    def get(cls) -> 'MinioService':
        # Note: This singleton getter might fail if called before __init__ 
        # because __init__ requires 'logger'. Ensure you initialize it once in main.py.
        if cls._instance is None:
            # Ideally, pass a logger here or handle initialization elsewhere
            raise Exception("MinioService not initialized") 
        return cls._instance