"""
Unit tests for users.services.key_service.

These tests use a test-only Fernet key — never the production key.
"""
from cryptography.fernet import Fernet
from django.test import TestCase, override_settings

from users.services.key_service import decrypt_api_key, encrypt_api_key, key_last4

TEST_ENCRYPTION_KEY = Fernet.generate_key().decode()


@override_settings(FIELD_ENCRYPTION_KEY=TEST_ENCRYPTION_KEY)
class EncryptApiKeyTests(TestCase):
    def test_encrypt_returns_non_empty_string(self):
        result = encrypt_api_key("ALPACA_TEST_KEY_AAAA")
        self.assertTrue(result)

    def test_encrypted_value_differs_from_plaintext(self):
        plaintext = "ALPACA_TEST_KEY_AAAA"
        self.assertNotEqual(encrypt_api_key(plaintext), plaintext)

    def test_empty_string_returns_empty(self):
        self.assertEqual(encrypt_api_key(""), "")

    def test_round_trip(self):
        plaintext = "ALPACA_TEST_KEY_AAAA"
        ciphertext = encrypt_api_key(plaintext)
        self.assertEqual(decrypt_api_key(ciphertext), plaintext)

    def test_different_encryptions_of_same_key_differ(self):
        # Fernet uses random IV — same plaintext produces different ciphertext each time.
        plaintext = "ALPACA_TEST_KEY_AAAA"
        self.assertNotEqual(encrypt_api_key(plaintext), encrypt_api_key(plaintext))


@override_settings(FIELD_ENCRYPTION_KEY=TEST_ENCRYPTION_KEY)
class DecryptApiKeyTests(TestCase):
    def test_decrypt_empty_returns_empty(self):
        self.assertEqual(decrypt_api_key(""), "")

    def test_invalid_ciphertext_raises_value_error(self):
        with self.assertRaises(ValueError):
            decrypt_api_key("not-valid-ciphertext")


class KeyLast4Tests(TestCase):
    def test_returns_last_4_chars(self):
        self.assertEqual(key_last4("abcdefgh"), "efgh")

    def test_empty_returns_empty(self):
        self.assertEqual(key_last4(""), "")
