"""
API key encryption/decryption service.

THIS IS THE ONLY FILE IN THE CODEBASE THAT MAY IMPORT OR USE Fernet.
All other modules that need to encrypt or decrypt API keys must call
the functions defined here. Never instantiate Fernet anywhere else.

Security rules (enforced by security-reviewer agent):
- Decrypted keys are never logged.
- Decrypted keys are never written to disk.
- Decrypted keys are never returned in API responses.
- Decrypted keys must be held in memory only for the duration of the
  external API call that requires them.
"""
from __future__ import annotations

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from cryptography.fernet import Fernet, InvalidToken


def _get_fernet() -> Fernet:
    """Return a Fernet instance using the project encryption key."""
    key: str = getattr(settings, "FIELD_ENCRYPTION_KEY", "")
    if not key:
        raise ImproperlyConfigured(
            "FIELD_ENCRYPTION_KEY is not set. "
            "Generate one with: python -c \"from cryptography.fernet import Fernet; "
            "print(Fernet.generate_key().decode())\""
        )
    return Fernet(key.encode() if isinstance(key, str) else key)


def encrypt_api_key(plaintext: str) -> str:
    """
    Encrypt an API key and return the base64 ciphertext.

    Call this before assigning to any *_encrypted model field.
    Never pass an already-encrypted value — it will double-encrypt.
    """
    if not plaintext:
        return ""
    f = _get_fernet()
    return f.encrypt(plaintext.encode()).decode()


def decrypt_api_key(ciphertext: str) -> str:
    """
    Decrypt an encrypted API key and return the plaintext.

    IMPORTANT: Handle the returned value with care.
    - Do NOT log it.
    - Do NOT store it in any persistent structure.
    - Use it immediately and let it go out of scope.

    Raises:
        ValueError: if the ciphertext is invalid or the key has rotated.
    """
    if not ciphertext:
        return ""
    f = _get_fernet()
    try:
        return f.decrypt(ciphertext.encode()).decode()
    except InvalidToken as exc:
        raise ValueError(
            "Failed to decrypt API key — the ciphertext may be corrupt "
            "or the encryption key may have changed."
        ) from exc


def key_last4(ciphertext: str) -> str:
    """
    Return the last 4 characters of the ciphertext for safe UI display.
    This is NOT a decryption — it reveals nothing about the plaintext.
    """
    return ciphertext[-4:] if ciphertext else ""


def plaintext_last4(ciphertext: str) -> str:
    """
    Decrypt the ciphertext and return the last 4 characters of the plaintext.
    Safe for UI display — shows the user which key they entered (e.g. "…X4bK").
    Returns "" if the ciphertext is blank or unreadable.
    """
    if not ciphertext:
        return ""
    try:
        return decrypt_api_key(ciphertext)[-4:]
    except ValueError:
        return ""
