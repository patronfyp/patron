# Architecture Decision Records

One file per decision, recording what was decided and why. See
`docs/DOCUMENTATION_GUIDE.md` §4 for the template and numbering rules.
Numbers are never reused — see the numbering note on ADR 0010 for why 0010,
0011 and 0013 are not the numbers originally planned for them in #24.

## Index

| # | Decision | Decided by |
|---|---|---|
| [0001](0001-monorepo-over-two-repos.md) | Monorepo over two repositories | Rafay |
| [0002](0002-javascript-over-typescript.md) | JavaScript over TypeScript | Rafay |
| [0003](0003-antd-over-tailwind.md) | Ant Design over Tailwind or MUI | Rafay |
| [0004](0004-eslint-pinned-to-9.md) | Pin ESLint to 9.x | Rafay |
| [0005](0005-uv-over-pip-or-poetry.md) | uv over pip or Poetry | Rafay |
| [0006](0006-react-query-and-zustand-over-redux.md) | React Query + zustand — Redux rejected | Rafay |
| [0007](0007-referrals-and-recommendations-as-separate-tables.md) | Referrals and Recommendations as separate tables — **superseded by 0019** | Rafay |
| [0008](0008-snake-case-in-json-payloads.md) | snake_case in JSON payloads | Rafay |
| [0009](0009-access-token-in-memory-refresh-token-in-localstorage.md) | Access token in memory, refresh token in localStorage | Rohan |
| [0010](0010-separate-user-identities-table-for-multi-provider-auth.md) | Separate `user_identities` table for multi-provider auth | Rafay |
| [0011](0011-account-linking-only-on-verified-email.md) | Account linking only on a provider-verified email | Rafay |
| [0012](0012-visual-design-language-for-hero-screens.md) | Visual design language for hero screens — **superseded by 0017** | Rafay |
| [0013](0013-linkedin-self-serve-scopes-only.md) | LinkedIn self-serve scopes only — Modules 1.1 and 2.9 rescoped | Rafay |
| [0014](0014-no-pkce-for-linkedin-oauth.md) | No PKCE for LinkedIn sign-in | Rafay |
| [0015](0015-uuid-primary-keys.md) | UUID primary keys instead of integers | Rafay |
| [0016](0016-multi-role-users-in-a-user-roles-table.md) | Multi-role users in a `user_roles` table | Rafay |
| [0017](0017-patron-2-0-visual-language-one-theme-file.md) | PATRON 2.0 visual language from Figma, one theme file — supersedes 0012 | Rafay |
| [0018](0018-local-disk-file-storage-behind-a-filestorage-interface.md) | Local-disk file storage behind a `FileStorage` interface | Rafay |
| [0019](0019-one-endorsements-table-with-a-type-column.md) | One `endorsements` table with a type column — supersedes 0007 | Rafay |
| [0020](0020-companies-verified-by-email-domain.md) | Companies, verified and joined by email domain | Rafay |
| [0021](0021-redis-for-rate-limiting.md) | Redis for rate limiting, failing open | Rafay |
| [0022](0022-resend-for-transactional-email.md) | Resend for transactional email | Rafay |
| [0023](0023-connection-type-from-verified-emails.md) | Connections, and their type worked out from verified emails | Rafay |
| [0024](0024-trigram-indexes-for-people-search.md) | Trigram indexes for people search | Rafay |
| [0025](0025-job-lifecycle-draft-open-closed.md) | Job lifecycle - draft, open, closed, with read-time expiry | Rafay |
| [0026](0026-job-board-search-and-saved-jobs.md) | Job board search, filters and saved jobs | Rafay |
| [0027](0027-ai-behind-one-interface-with-cache-and-limits.md) | AI behind one interface, with a cache, limits and prompt safety | Rafay |
| [0028](0028-endorsement-states-and-rules.md) | Endorsement states and rules, starting with recommendations | Rafay |
| [0029](0029-match-score-from-profile-and-job-fields.md) | Match score from profile and job fields, explained by AI on request | Rafay |
| [0030](0030-cv-builder-data-versions-and-pdf.md) | CV Builder - data shape, versions, auto-save and PDF | Rafay |
| [0031](0031-skills-suggestions-from-our-own-data.md) | Skills suggestions from what people already write | Rafay |
| [0032](0032-employee-referral-rules.md) | Employee referral rules, and the company's response | Rafay |
| [0033](0033-rate-limits-fail-closed-and-default-for-writes.md) | Rate limits that refuse when Redis is down, and a default for every write | Rafay |
| [0034](0034-refresh-token-cookie-rotation-and-logout.md) | The refresh token in an httpOnly cookie, used once, ended by sign-out | Rafay |
| [0035](0035-leaving-patron-delete-account-and-export.md) | Leaving Patron - deleting an account and downloading your data | Rafay |
| [0036](0036-recommendations-on-a-profile-only-when-turned-on.md) | A recommendation shows on a profile only when its subject turns it on | Rafay |
