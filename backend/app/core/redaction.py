"""Taking contact details and names out of text a person typed, before it goes
to the AI model, which must never get them (ADR 0027)."""

import re

# The length limits are what keep this fast on long text: without them every
# start position is scanned to the end of the line (a ReDoS).
_EMAIL_PATTERN = re.compile(r"[\w.+-]{1,64}@[\w-]{1,255}\.[\w.-]{1,255}")
# A run of digits with the usual separators, on one line.
_PHONE_IN_TEXT_PATTERN = re.compile(r"\+?\d[\d\-() \t]{7,25}\d")
# Fewer digits than this is something else: "2019 - 2023" has eight.
_MIN_PHONE_DIGITS = 9
# Personal pages spell the name out in their address.
_PROFILE_LINK_PATTERN = re.compile(
    r"(?:https?://)?(?:www\.)?(?:linkedin|github)\.com/\S+", re.IGNORECASE
)


def _phone_or_not(match: re.Match[str]) -> str:
    found = match.group()
    return "[phone]" if sum(c.isdigit() for c in found) >= _MIN_PHONE_DIGITS else found


def has_email(text: str) -> bool:
    return _EMAIL_PATTERN.search(text) is not None


def has_phone(text: str) -> bool:
    return any(_phone_or_not(match) == "[phone]" for match in _PHONE_IN_TEXT_PATTERN.finditer(text))


def redact(text: str, *full_names: str) -> str:
    """Strips email, phone, personal links and these people's names - whole,
    split across lines, or one part of it, since people rarely write a name
    exactly as the account does."""
    redacted = _EMAIL_PATTERN.sub("[email]", text)
    redacted = _PROFILE_LINK_PATTERN.sub("[link]", redacted)
    redacted = _PHONE_IN_TEXT_PATTERN.sub(_phone_or_not, redacted)
    for full_name in full_names:
        parts = full_name.split()
        if not parts:
            continue
        whole = r"\s+".join(re.escape(part) for part in parts)
        words = [rf"\b{re.escape(part)}\b" for part in parts if len(part) >= 3]
        redacted = re.sub("|".join([whole, *words]), "[name]", redacted, flags=re.IGNORECASE)
    return redacted
