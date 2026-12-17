from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    app_name: str = "Personal AI Stock Market Agent"
    app_env: str = "development"

    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    openai_api_key: str = Field(default="", validation_alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-6-luna", validation_alias="OPENAI_MODEL")
    indian_stocks_api_key: str = Field(
        default="",
        validation_alias="INDIANSTOCKSPIKEY",
    )
    premarket_price_ceiling_inr: float = Field(default=500, gt=0)
    premarket_max_stock_details: int = Field(default=3, ge=0, le=10)
    premarket_report_enabled: bool = True
    premarket_report_hour: int = Field(default=8, ge=0, le=23)
    premarket_report_minute: int = Field(default=30, ge=0, le=59)

    mongodb_uri: str = ""
    mongodb_database: str = "stock_market_agent"

    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    kite_api_key: str = ""
    kite_api_secret: str = ""
    kite_redirect_url: str = "http://127.0.0.1:8000/broker/zerodha/callback"

    use_mock_broker: bool = True
    mock_market_data: bool = True


settings = Settings()

