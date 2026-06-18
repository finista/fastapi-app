from pydantic_settings import BaseSettings, SettingsConfigDict


class ItemsConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ITEMS_", env_file=".env", extra="ignore")

    DEFAULT_PAGE_SIZE: int = 25
    MAX_PAGE_SIZE: int = 200


items_settings = ItemsConfig()
