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

## Lists on GitHub that we read (`github_list`)

Found on 31 December 2026: about 400 repositories from 35 searches on GitHub, 258 of them looked into, chosen by what their files hold and how often they change. "Fit" is the number of jobs that passed place, level, field and years that day, before copies were merged (7,598 in all, about 6,300 different ones).

| Repository | What is in it | Updated | Fit |
|---|---|---|---:|
| Paulie-Aditya/india-internships-and-fresher-jobs | employers' sites, Internshala, Unstop; all ask for 0 to 1 year | daily | 2,007 |
| Insideofcub/job-hunter-agent | Naukri (its LinkedIn and Indeed rows name no town and stay out) | twice a day | 1,302 |
| harsh7raj/jobwatch | employers' sites | daily | 775 |
| Shantil-K/job-radar | LinkedIn, Indeed, Naukri, employers' sites | daily | 721 |
| akshat0011/engineering-internship-india | LinkedIn, employers' sites | daily | 631 |
| TAKIGOKUL/personal-job-finder-radar | LinkedIn, Foundit, Unstop, Shine (its Telegram rows are skipped) | daily | 396 |
| mrmeghana/job-watch | Internshala, Shine, Cutshort, Apna, Wellfound | several times a day | 382 |
| Ayush-Kmr/jobradar-india-site | employers' sites | 30 December, keeps no history | 315 |
| Aiman-Momin/fresher-jobs-india, pavan512002/beep | Adzuna | daily | 154, 140 |
| Manjunadh86/fresher-jobs-worker | LinkedIn, Internshala | daily | 133 |
| stuketindia/India-Internships-and-Fresher-Jobs-2027 | employers' sites, all fields | several times a day, very new | 110 |
| Samyakjain2052/fresher-jobs-india | mixed, half of it not technical | daily | 86 |
| frontrunner-jobs/india-fresher-jobs | mixed | every 6 hours | 86 |
| gopi-354/jobhunt | LinkedIn, Internshala, Shine | daily | 81 |
| lampzi/New-Grad-Jobs-India | employers' sites | daily | 72 |
| Tivrin (two lists) | employers' sites; one only finance and consulting | daily | 55, 44 |
| iam-amd/aishu-public-job-listings | finance in Chennai | daily | 54 |
| claude121026-glitch/pune-job-radar | Adzuna and Jooble, Pune and Mumbai, mostly business jobs (added 1 January 2027) | daily | 316 |
| betheonebt1one-blip/india-jobs-portal | TCS and other large companies | daily | 54 |

- These lists belong to private people. One may stop, move or change its form any day: it then stands under "Sites that failed" in the report. Remove it if that lasts.
- Nobody checks these ads. Some recruiters behind them ask for money: a real employer never does.
- somesh-chaudhary/bengaluru-tech-openings (1 January 2027): 103 fitting jobs, but all of employers we read ourselves. Not added.
- No list for law was found; law jobs are only a few in the others.
- Not used: government job lists (other jobs), lists last changed weeks ago (BINGUMALLASUDHEESH, KovvaliPrameela: Naukri), and saved links without a company or title (romyaranjan08: Naukri).
