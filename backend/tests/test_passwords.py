"""If someone steals the users table, they must not be able to read or cheaply guess passwords."""

from argon2 import Type, extract_parameters

from app.services.passwords import hash_password, verify_password

PASSWORD = "correct horse battery staple"  # noqa: S105


def test_hash_does_not_contain_the_password() -> None:
    assert PASSWORD not in hash_password(PASSWORD)


def test_hash_is_argon2id_and_slow_enough() -> None:
    """The minimum comes from the OWASP Password Storage Cheat Sheet."""
    parameters = extract_parameters(hash_password(PASSWORD))
    assert parameters.type is Type.ID
    assert parameters.memory_cost >= 19_456  # KiB, so 19 MiB for every guess
    assert parameters.time_cost >= 2


def test_same_password_gets_a_different_hash_each_time() -> None:
    """A random salt hides which users share a password."""
    assert hash_password(PASSWORD) != hash_password(PASSWORD)


def test_right_password_is_accepted() -> None:
    assert verify_password(hash_password(PASSWORD), PASSWORD) is True


def test_wrong_password_is_rejected() -> None:
    """A wrong password is a normal event, so this returns False instead of crashing."""
    assert verify_password(hash_password(PASSWORD), PASSWORD + "!") is False
