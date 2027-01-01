# AGENTS.md: context for AI agents working on jobwatcher India

The one source of project context for every AI assistant (`CLAUDE.md`, `GEMINI.md` and `.github/copilot-instructions.md` only point here). For people: [README.md](README.md).

## What it is for

It collects **full-time jobs in India for graduates and juniors** in five fields: computer science (B.Tech), BCA, law (LLB, BA LLB), mechanical engineering and business administration (BBA). It runs only on GitHub Actions, every 40 minutes. It began on 30 December 2026 as a copy of the engine of the public project `jobwatcher` (Europe, student jobs); the two are separate and share nothing at run time.

Two goals rank above everything else: **never get blocked by a site**, and **never flood or lose alerts**.

## Decisions of the owner

- **Phone alerts are on** since 31 December 2026, by the owner's order. The report says which fields have a topic; a field without its secret stays silent. Actions > "test alerts" > Run workflow sends one test alert to each field and turns red when one is missing. If a round floods the phone, find the cause before the next one.
- Each field has its own ntfy topic, kept only as a GitHub secret. Never write a topic into a file, log or commit: the repository is public.
- Every 40 minutes (until 31 December 2026: every 20).
- Towns (30 December 2026): only Bengaluru, Hyderabad, Pune, Chennai, Mumbai, Ahmedabad and Coimbatore, plus fully remote jobs from anywhere in India (`filters.cities`). Hybrid is not remote.
- Business administration (BBA) was added as the fifth field on 31 December 2026: sales, marketing, HR, finance, banking, operations, customer service, purchasing. The most jobs of all fields fall under it.
- Employers from India itself were added on 30 December 2026, by the owner's order: those of [docs/indian-employers.md](docs/indian-employers.md) and more found in a published dataset (see Sources).
- Nothing runs in the background on the owner's PC.

## How a job is judged

1. **Place** (`filters.locations`, `Filters._in_india`): must name a place in India. ", IN" alone is Indiana, "TN, IN" is Tamil Nadu. A job without a place is looked up on its own page and dropped if that names none either. Then the town must be one of `filters.cities`, or the job fully remote, or the place names no town ("India").
2. **Title:** `filters.exclude` (internships, part time), then `filters.level` (senior words, and years in the title).
3. **Field** (`[topics.*]`, `fields.topics_of`): `words` minus `avoid`. One job may be in two fields. For `settings.open_titles` ("Graduate Engineer Trainee") the degrees named in the ad decide.
4. **Experience** (`[experience] max_years`, `fields.years_asked`): the ad's whole text is read once (`job_text.py`, by the same public interface as the list where there is one). "2-5 years" counts as 2; several demands count as the highest. "Not stated" stays in. Titles that say graduate or trainee stay in whatever the text says.

A company's first check saves its jobs silently. They stand on the pages at once as "not checked yet", and leave when their text was read and asks for more (`watcher.read_asks`: 160 ads a round, 12 per site).

In the code the one search is still called "student" (tables, function arguments), as in jobwatcher. It means "the search of this project".

## Politeness rules

- One 403 or 429 and that site is left alone for the run. Never work around a refusal, a bot check or robots.txt: no browser imitation, no proxies, no other addresses.
- Never contact Workable with guessed names, JOIN's bulk list or Remotive's feed; Glassdoor and Naukri pages not by program.
- Pauses between requests are in `http.py` (lanes per system) and `config.toml` (`request_gap_seconds`, `check_every_minutes`). Workday refuses quickly; keep it at 180 minutes. Oracle answered 429 on 31 December 2026: since then 8 seconds between requests and a check every 120 minutes.
- An answer without its list is an error, not "0 jobs". Compare with the site's own count before and after adding a company.

## Sources

- SmartRecruiters is asked with `country = "in"`, Eightfold with `location = "India"`, Phenom and Siemens with the search word "India". All others give their whole or newest list, and the filter picks India.
- Oracle and Workday give the newest 100 jobs of the whole world.
- **Indian sites** (`indian_sites.py`): `infosys` (one public list; jobs asking for more than `max_years` are left out by the reader), `zoho` (Zoho Recruit: `https://NAME.zohorecruit.in/jobs/Careers`, the jobs stand in the page as JSON; a page is about 2 MB, so every 6 hours, all of them in one lane), `law_jobs` with `format` = `barandbench`, `livelaw`, `lawbhoomi`, `lexibal`, `kingstubb` or `elp`.
- **`own_page`** reads an employer's own vacancy page: every link that matches `link_pattern` is a job. `title_part` picks the title inside a link that is a whole card (-1 is the last part), `location` is the town of cards that name none, and `{page}` in the address reads a list of several pages until one shows nothing new. Only for pages whose HTML holds the links.
- `topic = "law"` at a company: everything it lists counts as law, whatever the title says. Only for sources with nothing but law jobs.
- **How the employers of 30 December 2026 were found:** the daily job files of [Stapply](https://storage.stapply.ai/jobs/v1/manifest.json) name employer, place and address of 9 million jobs. Reading only a few columns (`country_iso`, `title`, `location`, `url`) of each system's Parquet file takes seconds; every employer with a fitting job of the last two months was then read once with our own reader before it was added. The Workday ones were taken from the dataset without a visit of their own: look at the first reports.
- **Darwinbox and Keka** (446 and 1,167 Indian employers) can't be visited (403, robots.txt). By the owner's decision of 31 December 2026 their jobs are read from the same published files, once a day when a new file is out (`ats_index` with `platform = "darwinbox"` or `"keka"`, `indexes._indian`). Their links are never opened by the program. Years and degrees come from the file, so jobs that ask for more than `max_years` never enter the list. The first read gave 250 fitting jobs of 151 employers.
- **Nine more systems from the same files** (31 December 2026): Workable, Cornerstone, BambooHR, Rippling, TalentBrew, Avature, JazzHR, Taleo and employers' own career sites. Only rows with the country India are unpacked. The first read gave about 150 fitting jobs. IBM's ads there never say how many years they want, so only its beginner titles count (`indexes._SILENT`). Wellfound (terms) and Manatal (recruiters, no dates) stay out.
- **Employers of 31 December 2026:** every employer in the files with a fitting job in the wanted towns was compared with the list. About 200 were read once and added, 271 on Workday were added without a visit. Employers already read through Phenom or Eightfold were not added a second time through Workday.
- **Seventeen more files and about 455 employers** (1 January 2027): Amazon, Apple, Meta, Tesla, UKG, Dayforce, Zoho Recruit, Recruiterbox, Pinpoint, Comeet, Y Combinator and others from the files (about 1,030 fitting jobs, 780 of them on Zoho); the employers from the same files, each read once first. Files in `indexes.UNDATED` name no day: a job new in the file counts as new. `zoho_recruit` keeps Zoho's own job number, so an employer that is also read directly alerts once. Amazon never says how many years it wants: only its beginner titles count. Left out: what refused (403/429) and systems with hardly a fit. Counts: [docs/indian-employers.md](docs/indian-employers.md).
- **Naukri and other job portals:** never visited. By the owner's order of 31 December 2026 their jobs come from job lists that other people keep in public GitHub repositories (`github_list`, `github_lists.py`): 20 lists, read every 3 hours. The table and how they were chosen: [docs/job-portals.md](docs/job-portals.md). Read it before you add or change one.
- `github_list` never opens a job's link. Town, day and years come from the list, or from the words of a Naukri link (`...-pune-0-to-1-years-301226...`). A row without a town or a day stays out, jobs older than 30 days too, and a list with nothing newer than 5 days becomes an error in the report.
- SuccessFactors lists only a title with the town in front ("Pune Software Developer MH"); `Filters.town_in` reads it. Some sites (ExxonMobil, Alstom, Halliburton) answer `/sitemap.xml` with a job feed instead, with clean titles and places but up to 18 MB, so every 4 hours (`sources._sf_feed`).
- "IN" is India's code and Indiana's. `config._INDIA_CODE` takes it for India in "Hyderabad, IN, 500032" (six digits), "IN-Pune" and "IND-29".
- Recruitee takes `url` instead of `account` for an employer that shows its jobs at its own address only.
- Greenhouse is nearly full (9 minutes per site and round): new boards get `check_every_minutes = 120`. Workday is over full: add no more of its boards.

## Files

| File | What it does |
|---|---|
| `config.toml` | All settings, words, the five fields and every company |
| `src/jobwatcher/fields.py` | Fields, years of experience, degrees |
| `src/jobwatcher/job_text.py` | The whole text of one job |
| `src/jobwatcher/config.py` | Loads the config; `Filters` |
| `src/jobwatcher/watcher.py` | One round: read lists, save, judge, alert |
| `src/jobwatcher/sources.py`, `indian_sites.py`, `github_lists.py` | One reader per hiring system |
| `src/jobwatcher/notify.py`, `alert_text.py` | Alerts, one ntfy channel per field |
| `src/jobwatcher/open_page.py` | The pages `OPEN-CS.md`, `OPEN-BCA.md`, `OPEN-LAW.md`, `OPEN-MECHANICAL.md`, `OPEN-BBA.md` and `open-jobs.json` |
| `.github/workflows/watch.yml` | The run; keeps the database on the `state` branch |

## Working here

- `bash scripts/check.sh` must end with ALL GREEN. What is special here is tested in `tests/test_india.py`; add a line there for every changed word or rule.
- Commit files by name. Never force-push `main`, never touch the `state` branch by hand.
- Before a push search the staged files for ntfy topics and e-mail addresses.
- After a push read the next report: `git fetch origin state`, `git show origin/state:README.md`.
