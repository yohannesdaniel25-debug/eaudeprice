"""Turn passwords into hashes that are safe to store, and check a login against them."""


def hash_password(password: str) -> str:
    """Return an Argon2id hash of the password. This text is what the database stores."""
    raise NotImplementedError


def verify_password(password_hash: str, password: str) -> bool:
    """Return True if the password matches the stored hash, and False if it does not."""
    raise NotImplementedError
