from cryptography.fernet import Fernet
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from uuid import uuid4
from cache.redis_tp import r
import os
import base64

class Encode:
    def __init__(self, user_id, file_id):
        redis_key = f"key:{user_id}:{file_id}"
        key = r.get(redis_key)
    
        if key:
            self.key = base64.b64decode(key) 
        else:
            self.key = AESGCM.generate_key(bit_length=256)
            r.set(redis_key, base64.b64encode(self.key).decode())

        self.aesgcm = AESGCM(self.key)

    def encrypt(self, chunk: bytes) -> tuple[bytes, bytes]:
        """
        Encrypts a chunk.
        Returns (nonce, ciphertext).
        """
        if not isinstance(chunk, (bytes, bytearray)):
            raise TypeError("chunk must be bytes")

        nonce = os.urandom(12)
        ciphertext = self.aesgcm.encrypt(nonce, chunk, None)
        return nonce, ciphertext

def decrypt(key: str, nonce: str, ciphertext: bytes) -> bytes:
    """
    Decrypts a chunk using AES-GCM.
    """
    if not key:
        raise ValueError("AES key is required")
    
    if not nonce or not ciphertext:
        raise ValueError("nonce and ciphertext are required")
    
    decoded_key = base64.b64decode(key)
    decoded_nonce = base64.b64decode(nonce)
    
    aesgcm = AESGCM(decoded_key)
    return aesgcm.decrypt(decoded_nonce, ciphertext, None)