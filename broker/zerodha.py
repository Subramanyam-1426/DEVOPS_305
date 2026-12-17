import asyncio
import hashlib
from typing import Any
from urllib.parse import urlencode

import httpx
from kiteconnect import KiteTicker

from broker.base_broker import BaseBroker
from config import settings
from database.token_store import EncryptedMongoTokenStore, TokenStoreError


class KiteAPIError(RuntimeError):
    pass


class ZerodhaBroker(BaseBroker):
    api_base_url = "https://api.kite.trade"
    login_base_url = "https://kite.zerodha.com/connect/login"

    def __init__(self) -> None:
        self._access_token: str | None = None
        self._token_store = (
            EncryptedMongoTokenStore()
            if settings.mongodb_uri and settings.kite_api_secret
            else None
        )

    @property
    def is_authenticated(self) -> bool:
        return self._access_token is not None

    @property
    def token_storage(self) -> str:
        return "encrypted_mongodb" if self._token_store is not None else "memory_only"

    def create_login_url(self, state: str) -> str:
        self._require_api_credentials()
        redirect_params = urlencode({"state": state})
        return (
            f"{self.login_base_url}?"
            f"{urlencode({'v': '3', 'api_key': settings.kite_api_key, 'redirect_params': redirect_params})}"
        )

    async def authenticate(self, authorization_code: str) -> dict[str, Any]:
        self._require_api_credentials()
        checksum = hashlib.sha256(
            f"{settings.kite_api_key}{authorization_code}{settings.kite_api_secret}".encode()
        ).hexdigest()

        try:
            async with httpx.AsyncClient(timeout=20) as client:
                response = await client.post(
                    f"{self.api_base_url}/session/token",
                    headers={"X-Kite-Version": "3"},
                    data={
                        "api_key": settings.kite_api_key,
                        "request_token": authorization_code,
                        "checksum": checksum,
                    },
                )
                response.raise_for_status()
                payload = response.json()
        except httpx.HTTPStatusError as exc:
            raise KiteAPIError(
                f"Kite token exchange failed with HTTP {exc.response.status_code}."
            ) from exc
        except httpx.RequestError as exc:
            raise KiteAPIError("Could not reach the Kite API during token exchange.") from exc
        except ValueError as exc:
            raise KiteAPIError("Kite returned an invalid token response.") from exc

        data = payload.get("data")
        access_token = data.get("access_token") if isinstance(data, dict) else None
        if payload.get("status") != "success" or not isinstance(access_token, str):
            raise KiteAPIError("Kite did not return an access token.")

        if self._token_store is not None:
            try:
                await asyncio.to_thread(self._token_store.save, access_token)
            except TokenStoreError as exc:
                raise KiteAPIError(
                    "Kite authorized the account, but secure token storage failed."
                ) from exc
        self._access_token = access_token
        return {"authenticated": True}

    async def restore_session(self) -> bool:
        if self._access_token:
            return True
        if self._token_store is None:
            return False
        try:
            self._access_token = await asyncio.to_thread(self._token_store.load)
        except TokenStoreError as exc:
            raise KiteAPIError(str(exc)) from exc
        return self._access_token is not None

    def create_ticker(self) -> KiteTicker:
        if not self._access_token:
            raise KiteAPIError("Zerodha is not connected. Complete the Kite login first.")
        return KiteTicker(
            api_key=settings.kite_api_key,
            access_token=self._access_token,
        )

    async def fetch_profile(self) -> dict[str, Any]:
        return await self._request("GET", "/user/profile")

    async def fetch_holdings(self) -> list[dict[str, Any]]:
        payload = await self._request("GET", "/portfolio/holdings")
        data = payload.get("data")
        if not isinstance(data, list):
            raise KiteAPIError("Kite returned an invalid holdings response.")
        return data

    async def fetch_positions(self) -> list[dict[str, Any]]:
        payload = await self._request("GET", "/portfolio/positions")
        data = payload.get("data")
        if not isinstance(data, dict) or not isinstance(data.get("net"), list):
            raise KiteAPIError("Kite returned an invalid positions response.")
        return data["net"]

    async def fetch_quotes(self, symbols: list[str]) -> dict[str, Any]:
        if not symbols:
            return {}
        params = [("i", symbol) for symbol in symbols]
        payload = await self._request("GET", "/quote", params=params)
        data = payload.get("data")
        if not isinstance(data, dict):
            raise KiteAPIError("Kite returned an invalid market quote response.")
        return data

    async def disconnect(self) -> None:
        self._access_token = None
        if self._token_store is not None:
            try:
                await asyncio.to_thread(self._token_store.delete)
            except TokenStoreError as exc:
                raise KiteAPIError(str(exc)) from exc

    async def _request(
        self,
        method: str,
        path: str,
        params: list[tuple[str, str]] | None = None,
    ) -> dict[str, Any]:
        if not await self.restore_session():
            raise KiteAPIError("Zerodha is not connected. Complete the Kite login first.")

        try:
            async with httpx.AsyncClient(timeout=20) as client:
                response = await client.request(
                    method,
                    f"{self.api_base_url}{path}",
                    headers={
                        "X-Kite-Version": "3",
                        "Authorization": (
                            f"token {settings.kite_api_key}:{self._access_token}"
                        ),
                    },
                    params=params,
                )
                response.raise_for_status()
                payload = response.json()
        except httpx.HTTPStatusError as exc:
            try:
                error_payload = exc.response.json()
            except ValueError:
                error_payload = {}
            error_type = (
                error_payload.get("error_type")
                if isinstance(error_payload, dict)
                else None
            )
            if error_type == "TokenException":
                await self.disconnect()
                raise KiteAPIError(
                    "Kite authorization expired or was revoked. Reconnect your account."
                ) from exc
            if exc.response.status_code == 403:
                message = error_payload.get("message")
                if isinstance(message, str):
                    message = " ".join(message.split())
                    message = message.replace(settings.kite_api_key, "[redacted]")
                    if self._access_token:
                        message = message.replace(self._access_token, "[redacted]")
                    message = message[:200]
                else:
                    message = "No additional reason was provided."
                raise KiteAPIError(
                    "Kite denied this request without confirming session expiry. "
                    "Check API entitlement. "
                    f"Error type: {error_type or 'unknown'}. "
                    f"Broker reason: {message}"
                ) from exc
            raise KiteAPIError(
                f"Kite API request failed with HTTP {exc.response.status_code}."
            ) from exc
        except httpx.RequestError as exc:
            raise KiteAPIError("Could not reach the Kite API.") from exc
        except ValueError as exc:
            raise KiteAPIError("Kite returned an invalid API response.") from exc

        if not isinstance(payload, dict) or payload.get("status") != "success":
            raise KiteAPIError("Kite API returned an unsuccessful response.")
        return payload

    @staticmethod
    def _require_api_credentials() -> None:
        if not settings.kite_api_key or not settings.kite_api_secret:
            raise KiteAPIError("KITE_API_KEY and KITE_API_SECRET must be configured locally.")


zerodha_broker = ZerodhaBroker()
