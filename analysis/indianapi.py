from typing import Any

import httpx

from config import settings

BASE_URL = "https://stock.indianapi.in"


class IndianAPIError(RuntimeError):
    pass


class IndianAPIStockNotFoundError(IndianAPIError):
    pass


async def _get_payload(
    endpoint: str,
    params: dict[str, str] | None = None,
) -> Any:
    if not settings.indian_stocks_api_key:
        raise IndianAPIError(
            "INDIANSTOCKSPIKEY is not configured in the local environment."
        )

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(
                f"{BASE_URL}{endpoint}",
                headers={"X-Api-Key": settings.indian_stocks_api_key},
                params=params,
            )
            response.raise_for_status()
            payload = response.json()
    except httpx.HTTPStatusError as exc:
        status_code = exc.response.status_code
        if status_code == 401:
            raise IndianAPIError("Indian API rejected the configured API key.") from exc
        if status_code == 429:
            raise IndianAPIError(
                "Indian API request limit or credits have been exceeded."
            ) from exc
        raise IndianAPIError(
            f"Indian API request failed with HTTP {status_code}."
        ) from exc
    except httpx.RequestError as exc:
        raise IndianAPIError("Could not reach the Indian API.") from exc
    except ValueError as exc:
        raise IndianAPIError("Indian API returned invalid JSON.") from exc

    if not isinstance(payload, (dict, list)):
        raise IndianAPIError("Indian API returned an invalid response.")
    if isinstance(payload, dict) and payload.get("error"):
        if payload.get("error") == "Stock not found":
            raise IndianAPIStockNotFoundError(
                "Indian API could not find that stock."
            )
        raise IndianAPIError("Indian API returned an error response.")
    return payload


async def fetch_stock_data(name: str) -> dict[str, Any]:
    payload = await _get_payload("/stock", {"name": name})
    if not isinstance(payload, dict):
        raise IndianAPIError("Indian API returned an invalid stock response.")
    return payload


async def fetch_trending_data() -> dict[str, Any]:
    payload = await _get_payload("/trending")
    if not isinstance(payload, dict):
        raise IndianAPIError("Indian API returned invalid trending data.")
    return payload


async def fetch_most_active_data(exchange: str) -> list[dict[str, Any]]:
    endpoint_by_exchange = {
        "NSE": "/NSE_most_active",
        "BSE": "/BSE_most_active",
    }
    endpoint = endpoint_by_exchange.get(exchange.upper())
    if endpoint is None:
        raise ValueError(f"Unsupported Indian stock exchange: {exchange}")

    payload = await _get_payload(endpoint)
    if not isinstance(payload, list) or not all(
        isinstance(item, dict) for item in payload
    ):
        raise IndianAPIError(
            f"Indian API returned invalid {exchange.upper()} most-active data."
        )
    return payload
