"""What a posting may not contain (#227): contact details, shouting, repeated
punctuation. Plain text in, a message out, no database.

Candidates reach a company through people they know, so a posting carries no
phone number, email address or link. The checks are written to let normal
postings through: salaries, years and technology names must not look like a
phone number or a web address.
"""

import re

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")

_SUFFIXES = "com|net|org|pk|io|co|edu|gov|info|biz|app|dev|ai|xyz"
# Starts with http:// or www., or is a name ending in a web suffix. The suffix may
# not be followed by a letter or a hyphen, so "the team.Co-op" is not a link.
_LINK = re.compile(
    rf"(?:https?://|www\.)\S+|\b[\w-]+(?:\.[\w-]+)*\.(?:{_SUFFIXES})(?![\w-])(?:/\S*)?",
    re.IGNORECASE,
)
# Names that end like a web address but are technologies.
_NOT_LINKS = frozenset({"asp.net", "vb.net"})

# +92 300 1234567, 0092 300 1234567, 0300-1234567, 03001234567, (042) 35761234,
# 923001234567. Starts with +, 00 or a 0 trunk prefix, or the 92 country code,
# which is what keeps "150000 - 200000", "2019 - 2023" and "3-5 years" out.
_PHONE = re.compile(
    r"""(?<![\w.])(?:
        (?:\+|00)\s?\d{1,3}[\s().-]*\d{2,4}[\s().-]*\d{3,4}[\s.-]*\d{3,5}
      | \(?0\d{2,3}\)?[\s-]?\d{7,8}
      | 92[\s-]?3\d{2}[\s-]?\d{7}
    )(?!\w)""",
    re.VERBOSE,
)

# Two or more of these in a row. A lone "+", "#" or "." is fine: C++, C#, Node.js.
_REPEATED_PUNCTUATION = re.compile(r"[!?*$%~=|]{2,}|\.{2,}")
# Short all-capital titles (QA, HR, SQL DBA) are acronyms, not shouting.
_SHOUTING_FROM = 8


def contact_details(text: str) -> str | None:
    """The kind of contact detail in this text ("an email address", "a link",
    "a phone number"), or None."""
    if _EMAIL.search(text):
        return "an email address"
    for found in _LINK.finditer(text):
        if found.group().lower() not in _NOT_LINKS:
            return "a link"
    if _PHONE.search(text):
        return "a phone number"
    return None


def contact_problem(text: str, field: str) -> str | None:
    """A message that says what to remove from `field`, or None when it is fine."""
    kind = contact_details(text)
    if kind is None:
        return None
    return (
        f"Remove {kind} from the {field}. Patron puts people in touch through the "
        "people they know, so a posting carries no contact details."
    )


def title_style_problem(title: str) -> str | None:
    """A message when a title shouts or piles up punctuation, else None."""
    # Only letters that have a case: Urdu has none, so it can never "shout".
    cased = [c for c in title if c.lower() != c.upper()]
    if len(cased) >= _SHOUTING_FROM and all(c.isupper() for c in cased):
        return "Write the title in normal capitals, for example 'Senior QA Engineer'."
    if _REPEATED_PUNCTUATION.search(title):
        return "Remove the repeated punctuation from the title."
    return None
