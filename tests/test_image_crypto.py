"""Tests for the encrypted live video adapter."""

from custom_components.ezviz_hp2.image_crypto import PsVideoDecryptor


def test_decryptor_can_buffer_an_encrypted_stream():
    decryptor = PsVideoDecryptor("ABCDEF")

    assert decryptor.feed(b"\x00\x00\x01\xba") == b""
