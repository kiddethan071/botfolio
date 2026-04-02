from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """
    Custom user model. API keys are stored encrypted — never access the
    *_encrypted fields directly. Use users.services.key_service instead.
    """

    # Encrypted at rest via key_service.encrypt_api_key().
    # Blank = key not yet provided by the user.
    alpaca_api_key_encrypted = models.TextField(blank=True, default="")
    alpaca_secret_key_encrypted = models.TextField(blank=True, default="")
    # Optional: falls back to the application-level ANTHROPIC_API_KEY if blank.
    claude_api_key_encrypted = models.TextField(blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "users_user"

    def __str__(self) -> str:
        return self.username

    # ------------------------------------------------------------------
    # Convenience properties — last 4 chars for UI display only.
    # Never expose more than this through any serializer or API response.
    # ------------------------------------------------------------------

    @property
    def alpaca_api_key_last4(self) -> str:
        """Returns last 4 chars of the *encrypted* ciphertext — safe for display."""
        return self.alpaca_api_key_encrypted[-4:] if self.alpaca_api_key_encrypted else ""

    @property
    def alpaca_key_is_set(self) -> bool:
        return bool(self.alpaca_api_key_encrypted)

    @property
    def claude_key_is_set(self) -> bool:
        return bool(self.claude_api_key_encrypted)
