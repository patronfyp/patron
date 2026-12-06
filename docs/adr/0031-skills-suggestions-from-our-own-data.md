# ADR 0031: Skills suggestions from what people already write

- **Status:** accepted
- **Date:** 2026-12-06
- **Decision by:** Rafay

## Context

Skills are typed free-hand in three places: a profile, a job and (soon) a CV.
The same skill then comes in several spellings ("Python", "python", "PYTHON"),
which hurts search and the match score (ADR 0029). Card #174 asks for an
autocomplete. A vetted list of skills is coming (#176), but is not here yet,
and the autocomplete should work with what we have.

What decides the design:
- It is called on every pause in typing, so it has to stay fast as the data
  grows.
- Real data only: no skills list we made up.
- Anyone can type anything into a profile, so a suggestion must not come from
  one person's single odd word.

## Decision

1. **One `skills` table.** `name` (how it is written), `key` (lowercase,
   trimmed, unique: the skill's identity), `uses` (how many times someone added
   it) and `curated` (from a vetted list). "Python" and "python" are one row;
   the first spelling used stays.
2. **Filled as people write.** When a profile's or a job's skills change, the
   ones that are new to that profile or job are counted (`skills.service.record`,
   part of the same transaction). A skill kept across edits is not counted
   again, so saving twice does not make it popular. A migration starts the table
   from what is already on jobs and profiles. CV skills are not counted: a CV is
   private.
3. **What is suggested.** Skills whose key starts with what was typed, most used
   first, at most 10, and only if `curated` or used at least **2** times. One
   word typed by one person is not offered to everyone. `GET /api/v1/skills?q=`,
   signed-in users only, 120 a minute.
4. **Prefix search as a range.** `key` is compared byte by byte (`COLLATE "C"`),
   and the search is `key >= prefix AND key < prefix + U+10FFFF` on the unique
   index. `LIKE 'pyt%'` looked right and was fast at first, but after a few
   runs Postgres plans a statement without knowing the prefix and then reads the
   whole table (22 ms at 120,000 skills, and growing). A range does not have
   that problem.
5. **#176 plugs in here.** The vetted list is loaded with `curated = true`, so
   its skills are always suggested. Nothing else changes.

## Consequences

**Positive**
- One spelling for each skill, found fast whatever the size.
- No invented data; a skill appears once enough people have used it.
- The curated list, when it arrives, needs no new design.

**Negative**
- `uses` counts additions, so it can be a little off (one person removing and
  re-adding a skill counts again). It only orders suggestions.
- A real skill that few people use is not suggested until a second addition.
  Until the curated list exists, a new install suggests little.
- A very short prefix that matches a large share of all skills has to sort them
  all (about 60-120 ms in a test with 120,000 skills where every skill starts
  with the same letters). Real lists spread over the alphabet.
- Offensive words used twice would be suggested. There is no moderation yet,
  the same as for headlines and bios; the curated list makes this smaller.

## Alternatives considered
- **Read the skills out of jobs and profiles on every search** - rejected: it
  scans every row each time (362 ms at 70,000 rows, rising with the data).
- **A hard-coded list in the frontend** - rejected: made-up data, and
  different from what the backend matches.
- **`LIKE 'prefix%'` with a pattern index** - rejected after measuring: see
  decision 4.
- **Counting CV skills too** - rejected: CVs are private.
- **Suggesting from the first use** - rejected: one odd word would reach
  everyone.
