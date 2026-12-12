# data/raw: source downloads

Files exactly as they came from a source, before cleaning. The cleaned master
lives in the Google Sheet (see the Data Collection Guide).

| File | Source | Licence | Downloaded | Notes |
|---|---|---|---|---|
| `hipo_pk_universities.csv` | [Hipo/university-domains-list](https://github.com/Hipo/university-domains-list), rows with `alpha_two_code = PK` | MIT | 2026-12-01 | 136 rows. Domains are unverified and may be outdated; confirm each on the university's own site. Some are not `.edu.pk`. |
| `wikidata_pk_universities.csv` | [Wikidata Query Service](https://query.wikidata.org), universities (Q3918) in Pakistan (Q843) | CC0 | 2026-12-01 | 320 rows, 294 unique items, 202 with a website. One item can repeat when it has several cities. No email domains and no HEC status. |
| `wikidata_pk_companies.csv` | [Wikidata Query Service](https://query.wikidata.org), items with an industry (P452) whose country or headquarters is Pakistan | CC0 | 2026-12-02 | 300 companies, one row each. 240 with a website, 243 with a city, 58 with a LinkedIn ID, 6 on PSX. Industry uses Wikidata's words, not the guide's list. Some are small or defunct. |
| `hec_recognized_universities.csv` | [HEC recognised universities](https://www.hec.gov.pk/english/universities/Pages/Recognised.aspx), the public list | Public government list | 2026-12-08 | 286 rows with sector, city and province. One page request. No websites or domains. |

## Skills list (`data/seed/skills_2026-12-08.csv`)

This list includes information from the [O*NET 31.0 Database](https://www.onetcenter.org/database.html)
by the U.S. Department of Labor, Employment and Training Administration
(USDOL/ETA). Used under the [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
license. O*NET® is a trademark of USDOL/ETA. The Patron team has modified some of
this information (a selection of names, shortened to how people write them).
USDOL/ETA has not approved, endorsed, or tested these modifications. Downloaded
2026-12-08.
