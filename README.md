# jobwatcher India

Looks at the career pages of about 1,900 employers every 40 minutes and 20 job lists on GitHub (with jobs of Naukri, LinkedIn, Indeed, Foundit, Internshala and others), and collects **full-time jobs in India for graduates and juniors**, sorted into five fields:

| Field | Page of open jobs (on the `state` branch) | Secret with its ntfy topic |
|---|---|---|
| Computer Science (B.Tech, B.E.) | `OPEN-CS.md` | `JOBWATCHER_NTFY_CS` |
| BCA | `OPEN-BCA.md` | `JOBWATCHER_NTFY_BCA` |
| Law (LLB, BA LLB) | `OPEN-LAW.md` | `JOBWATCHER_NTFY_LAW` |
| Mechanical Engineering | `OPEN-MECHANICAL.md` | `JOBWATCHER_NTFY_MECHANICAL` |
| Business Administration (BBA) | `OPEN-BBA.md` | `JOBWATCHER_NTFY_BBA` |

A job can be in two fields: most software jobs are open to B.Tech and to BCA graduates.

**Phone alerts are on.** Each field needs its secret (see below); a field without one stays silent.

## What gets in

- **Place:** Bengaluru, Hyderabad, Pune, Chennai, Mumbai, Ahmedabad and Coimbatore with their suburbs, and fully remote jobs from anywhere in India. A job that says only "India" stays in, because its town may be one of these.
- **Level:** no senior, lead or manager titles and no internships. An ad that asks for more than 1 year of experience is taken out as soon as its text was read. An ad that doesn't say how many years it wants stays in and says "not stated".
- **Field:** by the words in the title; for titles like "Graduate Engineer Trainee" by the degrees the ad names.

All words are in [config.toml](config.toml) and can be changed there.

## Start it on GitHub

1. Create an empty **public** repository named `jobwatcher-india` (public repositories may use GitHub's machines free of charge) and push this folder.
2. Open the **Actions** tab, choose **jobwatcher India** and press **Run workflow** once. The first check of every company only saves its jobs. It takes several runs until all companies had their turn.
3. After that it runs by itself. The reports and lists are on the branch `state`.

More punctual runs with cron-job.org: [CRON-SETUP.md](CRON-SETUP.md).

## Phone alerts

1. In the ntfy app, subscribe to one long, random topic name per field.
2. On GitHub: **Settings → Secrets and variables → Actions → New repository secret**, one per field, with the names in the table above.
3. In `config.toml` under `[notify.ntfy]` `enabled = true` switches them on, `false` off.

Only jobs that appear after that are alerted. A field without its secret stays silent. Never write a topic name into a file: whoever knows it can read along.

## Pause

Add an empty file named `PAUSED` to the repository. Delete it and press **Run workflow** to go on.
