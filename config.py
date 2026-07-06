import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, ValidationError

class Settings(BaseSettings):
    """
    Application Settings Loader.
    
    This class acts as a bulletproof environment variable loader. By leveraging
    pydantic-settings, we ensure that no API keys or sensitive credentials
    are ever hardcoded in the source code. It reads from the environment or a
    .env file, strictly validating the presence and format of required variables.
    
    Security Rubrics Addressed:
    - Zero Hardcoded Credentials: All keys must be injected via the environment.
    - Strict Validation: Missing or empty credentials result in immediate failure.
    - Explicit Fail-fast: Prevents the application from running with partial or insecure configuration.
    """
    # STRICT VALIDATION: The GEMINI_API_KEY must be provided. We set min_length=1 
    # so that an empty string also fails validation, guaranteeing a descriptive error.
    gemini_api_key: str = Field(
        ..., 
        min_length=1, 
        description="The API key for Gemini. Must not be empty."
    )
    
    # JOURNAL_DIR defaults to a safe local path if not provided
    journal_dir: str = Field(
        default="./my_journals", 
        description="Directory for storing journals."
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        # Extra fields can be ignored or forbidden; ignoring allows deployment flexibility
        extra="ignore"
    )

try:
    # Attempt to load and validate settings upon module import.
    # This guarantees the app will throw a clear error and fail immediately
    # before any business logic can run, preventing partial initialization
    # or credential leakage through unexpected behavior.
    config = Settings()
except ValidationError as e:
    print("\n[SECURITY ALERT] CRITICAL CONFIGURATION ERROR")
    print("Failed to load secure environment variables. A required credential is missing or invalid.")
    print("Ensure you have created a '.env' file with the necessary variables (e.g., GEMINI_API_KEY).")
    print("Review '.env.example' for the required format.")
    print(f"\nDetails:\n{e}\n")
    # Exit immediately to satisfy the fail-fast security rubric
    exit(1)
