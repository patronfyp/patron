# ADR 0030: CV Builder - data shape, versions, auto-save and PDF

- **Status:** accepted
- **Date:** 2026-12-05
- **Decision by:** Rafay

## Context

Module 2 lets a user build a CV from a template, keep several versions, edit
it with a live preview, and download a PDF. The sprint cards (#166-#175) all
build on a handful of choices made here: what a CV is in the database, what it
may contain, how two open tabs are kept from overwriting each other, what
"verified" means on a page the user writes, and how the PDF is made.

What decides the design:
- A CV is one document that is written and read as a whole. It is never
  searched or joined by its contents.
- The user types everything on it. The server must never trust that text, in
  the PDF or anywhere else.
- Patron's point is trust: a verified mark or a recommendation on a CV has to
  be something the server knows, not something the user wrote.
- The editor auto-saves, so concurrent saves are normal, not rare.
- Developers work on Windows laptops, CI runs Linux, and the deploy target is
  not chosen yet (#114).

## Decision

1. **One table, `cvs`.** Columns: `id`, `user_id` (cascade on delete), `name`
   (up to 60), `template`, `data` (JSONB), `version` (integer), `is_default`,
   `created_at`, `updated_at`. Indexes: `(user_id, updated_at)`, and a partial
   unique index on `user_id` where `is_default` so a user has one default.
2. **What a "version" is.** A version is a separate CV the user names, like
   "Backend CV" and "Data CV". It is not an edit history. At most **5 per user**.
   The cap is checked in the service after locking the user's row, so two
   creates at once cannot reach 6.
3. **The data is JSON checked by a Pydantic schema**, never accepted as a loose
   object.
   - Sections: summary, experience, education, skills, projects,
     certifications, languages, and custom sections.
   - Each entry has typed fields (title, organisation, dates, `bullets` as a
     list of short strings).
   - **No HTML is stored.** Bullets are plain text, so there is nothing to
     sanitise in the preview or the PDF, and the text stays readable by
     applicant-tracking systems. The cost is no bold or italics inside a line.
   - The order and visibility of sections are part of the data.
   - Caps: 20 entries per section, 12 bullets per entry, each text field
     limited in length, and **100 KB** for the whole document. Over the cap is a
     422 naming the field.
4. **The template is a name, not stored markup.** `classic`, `modern`,
   `compact`. All three are one column with no images, so an ATS can read them.
   Changing template never changes the data.
5. **Auto-save and conflict.** The editor sends the whole document with the
   `version` it started from. If that is still the saved version, the server
   saves and returns `version + 1`. If not, it answers **409 with the saved
   copy**, and the editor offers "keep mine" (resend on the new version) or
   "use the saved copy". There is no field-level merge: two tabs on one CV is
   rare and a whole-document rule is easy to explain and test.
6. **Verified marks are worked out on read, never stored.** The `data` has no
   field for a mark, so typing one is a 422. Each mark names the domain that
   proves it, such as `lums.edu.pk`, so a reader sees exactly what was proven.
   - **Education:** the institution is one we know the email domain of
     (the same list verification uses), and the user confirmed an email on
     that domain. Writing another school's name gives no mark, even with a
     confirmed email from somewhere else.
   - **Experience:** the organisation is the employer on the user's profile,
     and the user confirmed a work email. Work emails are only checked not to
     be a free mailbox (there is no company list yet), so the mark proves the
     domain, not the name; showing the domain makes that plain.
   - Names are compared ignoring case and repeated spaces. A university
     written differently from the list ("LUMS") gets no mark; the prefill
     copies the profile's exact name, so a CV started from the profile has it.
   - A link from education to the alumni area waits for that area (Sprint 10).
7. **Recommendations on a CV are references, not copies.** The CV stores up to
   5 recommendation ids, chosen by the candidate. On read and in the PDF the
   server loads only those that are still `submitted` and about this candidate
   (ADR 0028). A recommendation withdrawn later disappears from the CV
   without anyone editing it. It shows the recommender, how they know the
   candidate (professional or alumni), and the text.
8. **PDF is made on the server, by xhtml2pdf behind one function.**
   `render_pdf(html) -> bytes` is the only place that knows the library. The
   spike (5 Dec, one sample CV, Windows):

   | Option | Result | Verdict |
   |---|---|---|
   | WeasyPrint | Fails to start on Windows: `libgobject-2.0-0` not found (needs GTK installed on every machine) | rejected |
   | xhtml2pdf | 18-27 ms, 3 KB, pure Python, nothing to install, text extracts fully (headings and bullets) | **chosen** |
   | Chromium (Playwright) | 0.9 s from cold, 43 KB, a 124 MB browser to install in CI and on the server; renders Urdu correctly | the upgrade path |
   | Browser print | no server work, but differs between browsers | rejected |

   - Why xhtml2pdf: it runs the same on every laptop, in CI and on any host,
     and fast enough to render inside the request.
   - What it cannot do: a limited CSS subset (the templates use blocks and
     tables, no flex or grid), and **no Urdu or other right-to-left shaping**:
     those letters print as boxes (seen in the spike). CVs are expected in
     English. The CV Builder tells the user so if their text has such letters.
   - Switching to Chromium later changes `render_pdf` and the CI install
     step, not the API or the data.
   - **Safety:** all user text is escaped by the template engine. The
     renderer is given a fetcher that refuses every URL, so a CV cannot make
     the server request anything. A rendered CV is capped at 3 pages.
9. **Two renderers.** The editor's preview is React, the PDF is HTML on the
   server. To keep them from drifting, the three templates stay simple and
   share one written spec (fonts, sizes, spacing, section order), and each
   template has a test that checks the PDF contains every section's text.
10. **Who can do what.** Only the owner reads or writes a CV; anyone else gets
    a 404. The PDF is `Cache-Control: private, no-store`. A recommendation
    request can name one of the candidate's CVs; the endorser then reads its
    PDF only while the request waits (ADR 0028 decision 7), and an uploaded PDF
    still works when none is named. The endorser reads the CV as it is when
    they open it, not as it was when asked, and if the candidate deletes that
    CV the request falls back to the uploaded one (#170).
11. **Limits** (ADR 0021): 5 CVs per user, 120 saves a minute per user (the
    editor saves after a pause, so it stays far below that), and 20 PDFs an
    hour per user.
12. **API** (`/api/v1/cvs`): `GET /`, `POST /` (blank or prefilled from the
    profile), `GET /{id}`, `PUT /{id}` (with `version`), `PATCH /{id}` (rename,
    default, template), `POST /{id}/duplicate`, `DELETE /{id}`,
    `GET /{id}/pdf`. A list returns names, templates and dates only, in one
    query, never the data.
13. **AI.** Improve, tailor-for-a-job and the review (#149) go through
    `ai.service.ask` (ADR 0027) with prompts written on the server. The
    browser sends only the text and a job id, never a prompt. No name, email
    or phone is sent.

## Consequences

**Positive**
- The data is one validated document, so a save is one row and the editor and
  PDF cannot disagree about its shape.
- Nothing the user types can claim to be verified or recommended.
- Nothing HTML-shaped is stored, so there is no sanitising step to forget.
- The PDF renderer works on every machine with no install, and can be
  swapped without touching the API.
- Two tabs cannot silently overwrite each other.

**Negative**
- Whole-document saves mean a conflict loses the other tab's edits unless the
  user chooses the saved copy.
- No bold or italics inside a line.
- Urdu and other right-to-left text does not print in the PDF until we move
  to Chromium.
- The preview and the PDF are two renderers, so a template change is made
  twice.
- A work mark proves a domain, not a company name, until companies have a
  verified list; the mark shows the domain for that reason.

## Alternatives considered
- **A table per section** - rejected: a CV is read and written as a whole, and
  nothing queries inside it; it would turn every save into many rows.
- **Rich text (HTML) in entries** - rejected: it needs sanitising in two
  places and gives ATS-unfriendly output.
- **Storing `verified` in the data** - rejected: the user could set it.
- **Copying recommendation text into the CV** - rejected: a withdrawn
  recommendation would stay on the CV.
- **Edit history as versions** - rejected: what users want is a "Backend CV"
  and a "Data CV", not an undo log; the editor has undo for the session.
- **Last write wins, no conflict check** - rejected: auto-save from two tabs
  would silently lose work.
- **WeasyPrint** - rejected after the spike: it did not run on Windows.
- **Chromium for the PDF now** - kept as the upgrade: a 124 MB browser and
  about a second per render is more than the first release needs.
- **Browser print** - rejected: different output in every browser, and no
  server-side PDF for the recommendation flow.
