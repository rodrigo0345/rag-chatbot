from minio import Minio
from minio.error import S3Error

class MinIOHandler:
    def __init__(self, endpoint: str, access_key: str, secret_key: str, bucket : str, secure: bool = True):
        try:
            self.client = Minio(
                endpoint,
                access_key=access_key,
                secret_key=secret_key,
                secure=secure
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