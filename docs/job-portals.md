# Job portals in India: APIs and terms, checked on 31 December 2026

None of the big Indian portals offers a public interface for reading its vacancies. What is sold as a "Naukri API" is a third party's scraper.

| Portal | Public interface for jobs | What its terms say about programs | Decision |
|---|---|---|---|
| Naukri, Hirist, iimjobs (all Info Edge) | none; Naukri's internal address is not published for others | crawling and scraping forbidden | not by program |
| Internshala | none found | bots, scraping and data mining forbidden | not by program |
| Instahyre | none found | scraping only with written consent | not by program |
| Cutshort | yes, but for employers who look for candidates, not for jobs | scraping forbidden | no use |
| Apna | none found | bots forbidden for its HR contact finder; the rest not settled | not used |
| Foundit, Shine, Unstop | none found | refuse automated visits (403) | not by program |
| TimesJobs, Freshersworld, WorkIndia | none found | terms not found, or the site refuses | not used |
| NCS (government) | none found | its terms page names no interface | not used |

## Official interfaces of job search engines that cover India

- **Adzuna** (`https://api.adzuna.com/v1/api/jobs/in/search/1`): free key, given at once. Its terms allow personal job search and publishing its ads with the label "Adzuna" and its links. Not allowed without a licence: full job descriptions, and figures derived from the ads (counts, average salaries), so its jobs must stay out of any statistics page. The limits stand in the account. **The best choice.** Not built yet: it needs the owner's key as GitHub secrets.
- **Careerjet** (`https://search.api.careerjet.net/v4/query`): free key for publishers. It demands the address and browser of the visitor whose search caused each call. A program has no such visitor, so it doesn't fit.
- **Jooble** (`https://in.jooble.org/api/about`): key by form; its page refused our program (403). Leave it alone.

## Without a program

Naukri, Foundit, Internshala and the others send job alerts by e-mail. A person can set those up in their own account.
