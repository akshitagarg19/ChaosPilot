from pydantic_settings import BaseSettings, SettingsConfigDict
class Settings(BaseSettings):
    APP_NAME: str = 'ChaosPilot'
    APP_VERSION: str = '0.1.0'
    DATABASE_URL: str = 'sqlite:///./chaospilot.db'
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')
settings = Settings()
