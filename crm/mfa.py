"""RFC 6238 TOTP implemented with the standard library."""

import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote

from django.contrib.auth.hashers import check_password, make_password
from django.utils import timezone

from .models import MFADevice, MFARecoveryCode

STEP_SECONDS = 30
DIGITS = 6
RECOVERY_CODE_COUNT = 8


def new_secret():
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _code_at(secret, counter):
    padded = secret + "=" * (-len(secret) % 8)
    key = base64.b32decode(padded, casefold=True)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(value % (10 ** DIGITS)).zfill(DIGITS)


def current_step(at=None):
    return int((at if at is not None else time.time()) // STEP_SECONDS)


def totp(secret, at=None):
    return _code_at(secret, current_step(at))


def verify_totp(device, code, window=1):
    code = "".join(ch for ch in str(code) if ch.isdigit())
    if len(code) != DIGITS:
        return False
    now_step = current_step()
    for offset in range(-window, window + 1):
        step = now_step + offset
        if step <= device.last_used_step:
            continue
        if hmac.compare_digest(_code_at(device.secret, step), code):
            device.last_used_step = step
            device.save(update_fields=["last_used_step"])
            return True
    return False


def provisioning_uri(device, issuer="HouseThat Realtors"):
    label = quote(f"{issuer}:{device.user.get_username()}")
    return f"otpauth://totp/{label}?secret={device.secret}&issuer={quote(issuer)}&digits={DIGITS}&period={STEP_SECONDS}"


def grouped_secret(secret):
    return " ".join(secret[i:i + 4] for i in range(0, len(secret), 4))


def issue_recovery_codes(user):
    MFARecoveryCode.objects.filter(user=user).delete()
    codes = []
    for _ in range(RECOVERY_CODE_COUNT):
        raw = secrets.token_hex(5).upper()
        code = f"{raw[:5]}-{raw[5:]}"
        codes.append(code)
        MFARecoveryCode.objects.create(user=user, code_hash=make_password(code))
    return codes


def use_recovery_code(user, code):
    normalized = code.strip().upper()
    for item in MFARecoveryCode.objects.filter(user=user, used_at__isnull=True):
        if check_password(normalized, item.code_hash):
            item.used_at = timezone.now()
            item.save(update_fields=["used_at"])
            return True
    return False


def has_confirmed_device(user):
    return MFADevice.objects.filter(user=user, confirmed_at__isnull=False).exists()
