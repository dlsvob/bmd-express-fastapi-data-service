"""
Query parameter encryption utilities.

Uses Fernet (symmetric encryption) from the cryptography library.
Encryption key should be stored in environment variable QUERY_ENCRYPTION_KEY.
"""

import base64
import json
from typing import Dict, Any
from cryptography.fernet import Fernet
from fastapi import HTTPException


class QueryEncryption:
    """Handle encryption/decryption of query parameters"""

    def __init__(self, encryption_key: str = None):
        """
        Initialize encryption handler.

        Args:
            encryption_key: Base64-encoded Fernet key. If None, generates a new key.
        """
        if encryption_key:
            try:
                self.fernet = Fernet(encryption_key.encode())
            except Exception as e:
                raise ValueError(f"Invalid encryption key: {e}")
        else:
            # Generate a new key (for development/testing)
            key = Fernet.generate_key()
            self.fernet = Fernet(key)
            print(f"⚠️  Generated new encryption key: {key.decode()}")
            print("   Set QUERY_ENCRYPTION_KEY environment variable to persist this key")

    def encrypt_query_params(self, params: Dict[str, Any]) -> str:
        """
        Encrypt query parameters into a token.

        Args:
            params: Dictionary of query parameters

        Returns:
            Encrypted token string (URL-safe base64)

        Example:
            params = {
                "table": "categoryAnalysisResultsSets",
                "columns": "id,name",
                "where": "sex='Male'",
                "limit": 100
            }
            token = encrypt_query_params(params)
        """
        try:
            # Convert params to JSON
            json_str = json.dumps(params)

            # Encrypt
            encrypted = self.fernet.encrypt(json_str.encode())

            # Return as URL-safe string
            return encrypted.decode()

        except Exception as e:
            raise HTTPException(500, f"Failed to encrypt query: {str(e)}")

    def decrypt_query_params(self, token: str) -> Dict[str, Any]:
        """
        Decrypt query parameters from a token.

        Args:
            token: Encrypted token string

        Returns:
            Dictionary of query parameters

        Raises:
            HTTPException: If token is invalid or expired
        """
        try:
            # Decrypt
            decrypted = self.fernet.decrypt(token.encode())

            # Parse JSON
            params = json.loads(decrypted.decode())

            return params

        except Exception as e:
            raise HTTPException(400, f"Invalid or expired query token: {str(e)}")

    @staticmethod
    def generate_key() -> str:
        """
        Generate a new Fernet encryption key.

        Returns:
            Base64-encoded key string
        """
        return Fernet.generate_key().decode()


# Global instance
_encryption_instance = None


def get_encryption() -> QueryEncryption:
    """Get or create global encryption instance"""
    global _encryption_instance

    if _encryption_instance is None:
        from settings import settings
        _encryption_instance = QueryEncryption(settings.QUERY_ENCRYPTION_KEY)

    return _encryption_instance
