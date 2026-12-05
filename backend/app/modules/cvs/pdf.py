"""A CV as HTML for the PDF renderer (#169, ADR 0030 decisions 8 and 9).

Every value is escaped: all of it is typed by the user. Links are printed as
text, never as `<a>`, and there are no images, so the HTML has no URL for the
renderer to follow. The three templates share this markup and differ only in
their stylesheet, which uses the small CSS subset xhtml2pdf understands
(blocks and tables, no flex or grid).
"""

from html import escape

from .schemas import CvRead, Entry, Section

_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_EN_DASH = chr(0x2013)

_HEADINGS = {
    Section.SUMMARY: "Summary",
    Section.EXPERIENCE: "Experience",
    Section.EDUCATION: "Education",
    Section.SKILLS: "Skills",
    Section.PROJECTS: "Projects",
    Section.CERTIFICATIONS: "Certifications",
    Section.LANGUAGES: "Languages",
    Section.RECOMMENDATIONS: "Recommendations",
}

_RELATIONSHIPS = {
    "professional": "Professional connection",
    "alumni": "Fellow alumni",
    "both": "Colleague and fellow alumni",
}

_BASE = """
@page { size: a4 portrait; margin: 16mm 16mm 16mm 16mm; }
body { color: #22262b; }
h1 { margin: 0; padding: 0; }
h2 { margin: 10pt 0 3pt 0; padding: 0 0 2pt 0; }
p { margin: 0 0 3pt 0; }
ul { margin: 0 0 0 12pt; padding: 0; }
li { margin: 0; }
table.row { width: 100%; }
td.when { text-align: right; width: 32%; color: #67645b; }
.headline { margin-top: 2pt; }
.contact { color: #4a4842; }
.where { color: #4a4842; }
.mark { color: #0a6b47; }
.entry { margin-bottom: 5pt; }
.quote { font-style: italic; }
.by { color: #4a4842; margin-bottom: 5pt; }
"""

_TEMPLATES = {
    "classic": """
body { font-family: Times-Roman; font-size: 10.5pt; }
h1 { font-size: 20pt; text-align: center; }
.headline, .contact { text-align: center; }
h2 { font-size: 11pt; text-transform: uppercase; border-bottom: 0.6pt solid #22262b; }
""",
    "modern": """
body { font-family: Helvetica; font-size: 10pt; }
h1 { font-size: 22pt; color: #0c8558; }
h2 { font-size: 11pt; color: #0c8558; border-bottom: 1pt solid #0c8558; }
""",
    "compact": """
@page { size: a4 portrait; margin: 11mm 12mm 11mm 12mm; }
body { font-family: Helvetica; font-size: 9pt; }
h1 { font-size: 16pt; }
h2 { font-size: 9.5pt; text-transform: uppercase; margin-top: 6pt; border-bottom: 0.5pt solid #67645b; }
.entry { margin-bottom: 3pt; }
""",
}


def _e(value: str) -> str:
    return escape(value, quote=True)


def _month(value: str | None) -> str:
    if not value:
        return ""
    if len(value) == 7:
        return f"{_MONTHS[int(value[5:]) - 1]} {value[:4]}"
    return value


def _when(entry: Entry) -> str:
    start, end = _month(entry.start), "Present" if entry.current else _month(entry.end)
    if start and end:
        return f"{start} {_EN_DASH} {end}"
    return start or end


def _bullets(items: list[str]) -> str:
    items = [item for item in items if item]
    if not items:
        return ""
    return "<ul>" + "".join(f"<li>{_e(item)}</li>" for item in items) + "</ul>"


def _entries(entries: list[Entry], marks: list | None = None) -> str:
    out = []
    for index, entry in enumerate(entries):
        if not (entry.title or entry.organisation or entry.bullets):
            continue
        name = _e(entry.title)
        if entry.organisation:
            name += f"{', ' if entry.title else ''}{_e(entry.organisation)}"
        mark = marks[index] if marks and index < len(marks) else None
        if mark is not None:
            name += f' <span class="mark">&#10003; Verified · {_e(mark.domain)}</span>'
        location = f'<p class="where">{_e(entry.location)}</p>' if entry.location else ""
        out.append(
            '<div class="entry"><table class="row"><tr>'
            f"<td><b>{name}</b></td>"
            f'<td class="when">{_e(_when(entry))}</td>'
            f"</tr></table>{location}{_bullets(entry.bullets)}</div>"
        )
    return "".join(out)


def _section(cv: CvRead, section: Section) -> str:
    data = cv.data
    body = ""
    if section == Section.SUMMARY and data.summary:
        body = f"<p>{_e(data.summary)}</p>"
    elif section == Section.EXPERIENCE:
        body = _entries(data.experience, cv.marks.experience)
    elif section == Section.EDUCATION:
        body = _entries(data.education, cv.marks.education)
    elif section == Section.PROJECTS:
        body = _entries(data.projects)
    elif section == Section.CERTIFICATIONS:
        body = _entries(data.certifications)
    elif section == Section.SKILLS and data.skills:
        body = f"<p>{_e(', '.join(data.skills))}</p>"
    elif section == Section.LANGUAGES and data.languages:
        body = "<p>{}</p>".format(
            ", ".join(
                _e(f"{item.name} ({item.level})" if item.level else item.name)
                for item in data.languages
            )
        )
    elif section == Section.RECOMMENDATIONS and cv.recommendations:
        body = "".join(
            f'<p class="quote">&ldquo;{_e(item.recommendation)}&rdquo;</p>'
            f'<p class="by">&mdash; {_e(item.recommender.full_name)}, '
            f"{_e(_RELATIONSHIPS.get(item.relationship, ''))}, on Patron</p>"
            for item in cv.recommendations
        )
    elif section == Section.CUSTOM:
        return "".join(
            f"<h2>{_e(custom.heading)}</h2>{_bullets(custom.bullets)}"
            for custom in data.custom
            if custom.heading
        )
    return f"<h2>{_HEADINGS[section]}</h2>{body}" if body else ""


def cv_html(cv: CvRead) -> str:
    """The whole CV as one HTML document, sections in the user's order."""
    basics = cv.data.basics
    contact = " · ".join(
        _e(value) for value in [basics.city, basics.email, basics.phone, *basics.links] if value
    )
    head = f"<h1>{_e(basics.full_name)}</h1>"
    if basics.headline:
        head += f'<p class="headline">{_e(basics.headline)}</p>'
    if contact:
        head += f'<p class="contact">{contact}</p>'
    hidden = set(cv.data.layout.hidden)
    order = list(dict.fromkeys([*cv.data.layout.order, *Section]))
    sections = "".join(_section(cv, section) for section in order if section not in hidden)
    style = _BASE + _TEMPLATES.get(cv.template, _TEMPLATES["classic"])
    return (
        '<!DOCTYPE html><html><head><meta charset="utf-8">'
        f"<title>{_e(basics.full_name or cv.name)}</title><style>{style}</style></head>"
        f"<body>{head}{sections}</body></html>"
    )
