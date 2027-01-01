"""Display pseudonym for Android evidence; never use it to address adb.

Only summary, child stdout and stress records are redacted at these collection
points. The custodian keeps raw external captures private; a blind reviewer
receives a separately prepared anonymous A/B packet, not the archive."""
import hashlib


def short_id(serial):
    if not serial:
        raise ValueError('empty device serial')
    return hashlib.sha256(serial.encode('utf8')).hexdigest()[:12]


def redact(text, serial):
    return text.replace(serial, short_id(serial))
