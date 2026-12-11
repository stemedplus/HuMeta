# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Email updates for people who recommend or send feedback without a GitHub account.

The app's Recommend forms and feedback box can take an email address. GitHub issues and pull requests
are public, so the address is never written there as text: it is encrypted with this public key
(RSA-OAEP, SHA-256), and only the ciphertext goes into a hidden marker in the issue or pull request.
The private key is a GitHub Actions secret (``NOTIFY_PRIVATE_KEY``) in the HuMeta and humeta-library
repositories; ``scripts/notify_submitter.py`` uses it to email the person once when a maintainer asks a
question and once when the submission is decided. Nothing else uses the address.

A deployment can replace the key with the secret ``NOTIFY_PUBLIC_KEY`` (PEM). With no key, the
email box is not shown.
"""
from __future__ import annotations

import base64
import re

#: The public half of the notification key. The private half is the NOTIFY_PRIVATE_KEY Actions secret.
PUBLIC_KEY_PEM = """
-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA0W6YatgFS5OVYzCECwEj
5shd0diVFSVLwbmco9wcLFazmw02Y8ZuYTOOPQ1zcgGcTuOWP20Nby2SsLcqFcqq
zpwCn4wHaiCGU2wIenzGjzX4Qk804SvbdBeKh8ikOvE1XOxA6tdnu363tYqVN+Xn
DbTAMol1MA/DPil9vSAICjFo1B38seMp2QPT0AogrDUEB/TCzMd/aU83WU6trnQX
TLcTb14asYLIdQ85SWaGmoZ4h0o4M0BcatQk8JKApXDkbe38trGS+TjLcVdKp+Bl
7XCY3/HGmwmA/k3vkY8VyTilFkVFERI6ARXE5wRaYA5ZldLtF2Le1BlsJJfx0fcK
hwIDAQAB
-----END PUBLIC KEY-----
"""

MARKER = re.compile(r"<!--\s*humeta-notify\s+v1\s+([A-Za-z0-9+/=]+)\s*-->")
EMAIL = re.compile(r"^[^@\s<>\"',;]+@[^@\s<>\"',;]+\.[A-Za-z]{2,}$")
MAX_EMAIL = 190  # fits one RSA-2048 OAEP-SHA256 block
NOTE = ("Optional. We email you when a maintainer asks a question and when this is decided. Your address is "
        "encrypted before it reaches GitHub, is never shown publicly, and is used for nothing else.")


def email_problems(email: str) -> list[str]:
    email = (email or "").strip()
    if not email:
        return []
    if len(email) > MAX_EMAIL or not EMAIL.match(email):
        return ["That email address doesn't look right. Check it, or leave the box empty."]
    return []


def _public_key(pem: str | None = None):
    from cryptography.hazmat.primitives import serialization
    text = (pem if pem is not None else PUBLIC_KEY_PEM).strip()
    return serialization.load_pem_public_key(text.encode("ascii")) if text else None


def available(pem: str | None = None) -> bool:
    try:
        return _public_key(pem) is not None
    except Exception:  # noqa: BLE001 - a bad key just hides the box
        return False


def encrypt(email: str, pem: str | None = None) -> str:
    """The address, encrypted for the notification workflow (base64), or '' if none was given."""
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding
    email = (email or "").strip()
    if not email:
        return ""
    if email_problems(email):
        raise ValueError(email_problems(email)[0])
    key = _public_key(pem)
    if key is None:
        return ""
    token = key.encrypt(email.encode("utf-8"), padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(),
                                                            label=None))
    return base64.b64encode(token).decode("ascii")


def marker(token: str) -> str:
    """The hidden line that carries the encrypted address in an issue or pull request body."""
    if not token:
        return ""
    return ("\n\n_The recommender asked for email updates: a question you comment here, and the decision "
            "(merge or close, with a short note), are emailed to them, and their reply comes back by email._"
            f"\n<!-- humeta-notify v1 {token} -->")


def find_token(text: str) -> str:
    m = MARKER.search(text or "")
    return m.group(1) if m else ""
