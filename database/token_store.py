import base64
import hashlib
from datetime import datetime, timezone

from cryptography.fernet import Fernet, InvalidToken
from pymongo import MongoClient
from pymongo.errors import PyMongoError

from config import settings


class TokenStoreError(RuntimeError):
    pass


def _cipher_for_secret(api_secret: str) -> Fernet:
    if not api_secret:
        raise TokenStoreError("KITE_API_SECRET is required to encrypt stored tokens.")
    key_material = hashlib.sha256(
        b"personal-stock-market-agent:kite-token:v1:" + api_secret.encode()
    ).digest()
    return Fernet(base64.urlsafe_b64encode(key_material))


class EncryptedMongoTokenStore:
    document_id = "zerodha_access_token"

    def __init__(self) -> None:
        if not settings.mongodb_uri:
            raise TokenStoreError("MONGODB_URI is required for encrypted token storage.")
        self._client = MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=5000)
        self._collection = self._client[settings.mongodb_database]["broker_connections"]
        self._cipher = _cipher_for_secret(settings.kite_api_secret)

    def save(self, access_token: str) -> None:
        encrypted = self._cipher.encrypt(access_token.encode("utf-8")).decode("ascii")
        try:
            self._collection.replace_one(
                {"_id": self.document_id},
                {
                    "_id": self.document_id,
                    "provider": "zerodha",
                    "access_token_encrypted": encrypted,
                    "updated_at": datetime.now(timezone.utc),
                },
                upsert=True,
            )
        except PyMongoError as exc:
            raise TokenStoreError("Could not save the encrypted broker token to MongoDB.") from exc

    def load(self) -> str | None:
        try:
            record = self._collection.find_one(
                {"_id": self.document_id},
                {"access_token_encrypted": 1},
            )
        except PyMongoError as exc:
            raise TokenStoreError("Could not read the encrypted broker token from MongoDB.") from exc

        if record is None:
            return None
        encrypted = record.get("access_token_encrypted")
        if not isinstance(encrypted, str):
            raise TokenStoreError("Stored broker token has an invalid format.")
        try:
            return self._cipher.decrypt(encrypted.encode("ascii")).decode("utf-8")
        except (InvalidToken, UnicodeDecodeError) as exc:
            raise TokenStoreError(
                "Stored broker token could not be decrypted; reconnect the account."
            ) from exc

    def delete(self) -> None:
        try:
            self._collection.delete_one({"_id": self.document_id})
        except PyMongoError as exc:
            raise TokenStoreError("Could not remove the encrypted broker token from MongoDB.") from exc

