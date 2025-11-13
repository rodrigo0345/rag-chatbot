from minio import Minio
from minio.error import S3Error

class MinIOHandler:
    def __init__(self, endpoint: str, access_key: str, secret_key: str, bucket : str, secure: bool = True):
        try:
            self.client = Minio(
                endpoint,
                access_key=access_key,
                secret_key=secret_key,
                secure=False
            )
            self.bucket = bucket

        except Exception as e:
            raise ConnectionError(f"Não foi possível conectar ao MinIO: {e}")

    def get_attachment_bytes(self, object_name: str) -> bytes:
        try:
            response = self.client.get_object(self.bucket, object_name)
            print("ENCONTREI IMAGEM!")
            return response.read()

        except S3Error as e:
            raise FileNotFoundError(f"Erro ao aceder ao objeto '{object_name}' no bucket '{self.bucket}': {e}")

        finally:
            if 'response' in locals() and response:
                response.close()
                response.release_conn()


"""
from minio import Minio
from minio.error import S3Error
import time
from typing import Optional


class MinIOHandler:
    _instance: Optional['MinIOHandler'] = None
    _client: Optional[Minio] = None

    def __init__(self, endpoint: str, access_key: str, secret_key: str, bucket : str, secure: bool):

        if MinIOHandler._client:
            return  # Already initialized

        try:
            self.bucket_name = bucket
            MinIOHandler._client = Minio(
                endpoint,
                access_key=access_key,
                secret_key=secret_key
            )

            self._ensure_bucket_exists()
        except KeyError as e:
            print(f"Missing MinIO environment variable: {e}")
            raise
        except Exception as e:
            print(f"Failed to initialize Minio client: {e}")
            raise

    def _ensure_bucket_exists(self):
        try:
            if self._client.bucket_exists(self.bucket_name):
                print(f"MinIO bucket '{self.bucket_name}' already exists.")
            else:
                print("BUCKET doesn't exist!!!!")

        except S3Error as e:
            print(f"Error checking/creating MinIO bucket: {e}")
            raise

    def get_attachment_bytes(self, object_name: str) -> bytes:
        response = None
        last_exc: Optional[Exception] = None
        for attempt in range(1, 4):
            try:
                response = self.client.get_object(self.bucket, object_name)
                print(f"ENCONTREI IMAGEM: {object_name} (attempt {attempt})")
                return response.read()

            except S3Error as e:
                raise FileNotFoundError(f"Erro ao aceder ao objeto '{object_name}' no bucket '{self.bucket}': {e}")

            except Exception as e:
                last_exc = e
                wait = 0.5 * attempt
                print(f"Attempt {attempt} failed to fetch '{object_name}' from MinIO: {e}. Retrying in {wait}s...")
                time.sleep(wait)

            finally:
                if response:
                    try:
                        response.close()
                        response.release_conn()
                    except Exception:
                        pass

        raise ConnectionError(f"Falha ao obter o objeto '{object_name}' de {self.endpoint} após 3 tentativas: {last_exc}")


"""