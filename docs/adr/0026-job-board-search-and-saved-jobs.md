# ADR 0026: Job board search, filters and saved jobs

- **Status:** accepted
- **Date:** 2026-11-29
- **Decision by:** Rafay

## Context

The jobs board (#130, Modules 4.2-4.6) lets any signed-in user browse open
jobs, search them, filter them, open one and save it. It has to stay fast as
jobs grow, and must never show drafts or closed jobs to outsiders.

## Decision

1. **Who sees the board:** every signed-in user, whatever their role. Referrers
   need it to find jobs to refer people to. Only open, unexpired jobs are
   listed (the shared `status_filter`, ADR 0025).
2. **Text search (`q`)** matches part of the job title or company name, or a
   whole skill, ignoring case:
   - GIN trigram indexes on `jobs.title` and `companies.name`, matched with
     `ILIKE` on the raw columns, as in ADR 0024;
   - skills through `skill_keys`, a generated column holding `skills`
     lowercased (an `IMMUTABLE` SQL function, `jobs_skill_keys`), with a GIN
     index for `@>`;
   - each part is its own lookup and the ids are combined with `UNION`, since
     an `OR` across the jobs-companies join would make Postgres scan.
   `q` under 2 characters is ignored.
3. **Filters**, all optional and combinable:
   - location: part of the place (trigram index on `jobs.location`);
   - work mode, job type, level: any of the values sent (each can repeat, as
     the filter checkboxes allow several; amended in #132);
   - skills: the job has **any** of them (`&&` on `skill_keys`), at most 10;
   - salary: the ranges overlap. A job with no salary at all is left out; a
     job with only one end is open on the other.
4. **Pages:** newest published first, 20 by default, at most 50, with a total.
   Cards leave out the description and requirements; `GET /jobs/{id}` has them.
5. **No N+1:** each card's company and "saved" flag come from the same query
   (join `companies`, left join my `saved_jobs` row). A page is two queries
   (count and rows) whatever its size; a test checks this.
6. **Visibility of one job:** an open job opens for anyone. A draft, closed or
   expired job opens only for its own company's team; for everyone else it is
   a 404, so its existence isn't shown.
7. **Saved jobs:** a `saved_jobs` table keyed by (user, job). Only an open job
   can be saved; saving and unsaving twice are both fine. A saved job that
   later closes stays in the list, marked with its status.
8. **Rate limit:** 60 board requests a minute per user (ADR 0021), so the
   board can't be scraped.

## Measured

50,000 jobs at 500 companies (90% open), first page of 20, best of 5:

| Query | Without index | With index |
|---|---|---|
| No filter, newest first | 67.6 ms, full scan | 0.1 ms, `(status, published_at)` |
| Rare search (`q=9999`, 5 matches) | 81.3 ms, full scan | 0.4 ms, trigram + skills indexes |
| Skills any of (rust, kotlin) | 23.9 ms, full scan | 0.1 ms, walks newest first |
| Common search (`q=engineer`, 1 in 3 jobs) | 98.1 ms | 66.5 ms, Postgres still scans |
| Count for a common search | 58.9 ms | 32.1 ms |

Measured inside a transaction that was rolled back; fresh GIN entries were
merged first (`gin_clean_pending_list`), as autovacuum does in normal running.

## Consequences

**Positive**
- Searches and filters stay index-backed; no search service to run.
- Skills match whatever case the recruiter typed, kept in sync by Postgres.

**Negative**
- Four more indexes and a generated column to keep up on every job write.
- Skill search matches whole skills only ("pyth" finds no skill, though it
  would find a title).
- The total is counted on every page. If that gets slow, the board can switch
  to "more results" paging without a total.

## Alternatives considered
- **Full-text search (`tsvector`)** - rejected: built for words, not partial
  titles like "eng", and company names don't stem.
- **Lowercasing skills when saving them** - rejected: the recruiter's own
  casing ("FastAPI") should show on the job.
- **A search engine (Elasticsearch, Meilisearch)** - rejected: another
  service to host and keep in sync, for this project's size.
- **Jobs without a salary matching a salary filter** - rejected: the filter
  should mean what it says.
