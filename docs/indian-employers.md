# Indian employers and job portals, checked on 30 December 2026

The employers of the first table and the readers of the second part (Infosys, Zoho, the four law sources) are in `config.toml` since the same day. What is still out stands below. 792 employers from a published dataset (AGENTS.md, Sources) and the first table were read once the same day: 734 worked and were added (SixSense and PAMP forbid it in robots.txt and stay out), with 4,861 fitting jobs before the experience check; 97 on Workday were added without a visit. 129 start-up names were also tried on Greenhouse, Lever, Ashby, SmartRecruiters and Recruitee: 23 boards found. "Fit" counts open jobs that pass place, level and field by their titles; the years of experience in the ads were not applied.

## Readable, with a reader we have

| Employer | System | Address or board | Jobs listed | Fit |
|---|---|---|---:|---:|
| Wipro | SuccessFactors | careers.wipro.com | 6,207 | 419 |
| Birlasoft | SuccessFactors | jobs.birlasoft.com | 583 | 92 |
| Cognizant | xmljobs | careers.cognizant.com/india-en/jobs/xml/?rss=true (10 MB, once every few hours at most) | 1,843 | 63 |
| Zensar | Oracle | detected from www.zensar.com/careers/ | newest 100 | 57 |
| Mahindra & Mahindra | SuccessFactors | jobs.mahindracareers.com | 511 | 22 |
| Royal Enfield | Phenom | careers.royalenfield.com/us/en | 82 | 11 (all India) |
| Maruti Suzuki | Phenom | careers.marutisuzuki.com/in/en | 216 | 4 |
| Bajaj Auto | SuccessFactors | careers.bajajauto.com | 438 | 4 |
| UPL | SuccessFactors | careers.upl-ltd.com | 29 | 4 |
| Hexaware | Oracle | fa-etqo-saasfaprod1.fa.ocs.oraclecloud.com, CX_1 | newest 100 | 3 |
| Sun Pharma | SuccessFactors | careers.sunpharma.com | 313 | 3 |
| Paytm | Lever | paytm | 187 | 3 |
| Mastek | SuccessFactors | careers.mastek.com | 37 | 2 |
| Sigmoid, HighRadius | Greenhouse | sigmoid, highradius | 46, 58 | 2, 2 |
| CRED, Meesho | Lever | cred, meesho | 12, 61 | 1, 1 |
| Groww, Zenoti | Greenhouse | groww, zenoti | 9, 57 | 1, 1 |
| Swiggy | SmartRecruiters | Swiggy | 119 | 1 |
| Sarvam AI | Ashby | detected from www.sarvam.ai/careers | 48 | 1 |
| EXL | Oracle | detected from www.exlservice.com/careers | newest 100 | 1 |
| Tata AutoComp, Biocon, Tata International, Kalpataru | SuccessFactors | careers.tataautocomp.com, careers.biocon.com, careers.tatainternational.com, careers.kalpataruprojects.com | 25, 291, 8, 1 | 1 each |
| Hero MotoCorp, Tata Electronics, Tata Power, Tata Projects, Tata Consumer, Lupin, Cipla, Air India, Razorpay, Glance, Zeta, Druva, SpotDraft, UnitedLex, Observe.AI | as detected | | | 0 now |

Small boards from the start-up search, their jobs not looked at one by one: ixigo (`Ixigo`), Cars24, Lendingkart, Unacademy, Upstox, Whatfix (all SmartRecruiters), Scaler (Ashby `scaler`).

Left out: Slice (Greenhouse `slice` lists jobs in the UK and Skopje, another company), River (Ashby `river`, owner not confirmed), Composio (Ashby, no job with a place in India passed the check).

## Read with new readers (`indian_sites.py`)

- **Infosys:** public list with place, years and degree for each job: 1,145 jobs, 609 fit, 13 of them ask for at most 1 year.
- **Zoho** (and other firms on Zoho Recruit): the jobs stand in the careers page itself.
- **Law:** LiveLaw's job feed (only the 4 newest), Bar and Bench's legal-jobs page (23 vacancies), King Stubb & Kasiva, Economic Laws Practice (6 vacancies). Titles name no field words, so these sources count as law as a whole.
- **Not built, HCLTech:** 13,245 jobs, but the list names no places; each job's own page would have to be opened.

## Refuse or forbid automated visits, and other portals

- **Darwinbox** (Thermax, Sonata Software, K&S Partners) answers 403. **Keka** and **TurboHire** (Flipkart, JSW) and Workline (Blue Star) forbid it in robots.txt.
- HDFC Bank, NTPC, Motherson, JSA, Ather Energy, Happiest Minds, NPCI, Integreon.
- Job portals (Naukri, Internshala and others): see [job-portals.md](job-portals.md).
- Freshersworld's feed names no job titles; FreshersNow's is mostly police, bank and exam news.

## No readable job list found yet (own system, sign-in, or loaded by script)

TCS, Tech Mahindra, LTIMindtree (now LTM), Coforge, Capgemini, Tata Elxsi and KPIT (job links on their own pages, a small reader may do), Virtusa, L&T and Aditya Birla (PeopleStrong), Tata Steel, Mphasis and Axis Bank (RippleHire), Tata Motors, Adani, Reliance, Jio, PhonePe, Ola Electric, Cyril Amarchand Mangaldas, Khaitan, Trilegal.

## Second search, 31 December 2026

By town and field, from lists of employers (Hyderabad and Bengaluru aerospace, Ahmedabad IT, Coimbatore engineering, Chakan and Sriperumbudur car industry, top law firms, legal process outsourcing) and from the published job files.

- **Own vacancy pages, read with `own_page`:** TatvaSoft, Rapidops, Gateway Group (Ahmedabad); Vakilsearch, Ideas2IT (Chennai); Kovai.co, Propel Industries (Coimbatore); Tanla (Hyderabad); Cybage (Pune); Bharat Fritz Werner, Triveni Turbine (Bengaluru); GlobalLogic, Responsive, Lexplosion, Sagacious IP, GeoPITS, MAQ Software, Forbes Marshall.
- **Law:** the blogs LawBhoomi (about 15 posts a day) and Lexibal. Most law firms take applications by e-mail only and list nothing.
- **Already covered by the Darwinbox and Keka files:** Uno Minda, Ashok Leyland, Kirloskar Oil Engines, Praj, Pixxel, Data Patterns, LMW, Thermax, Shardul Amarchand, Evalueserve, LatentView, Datamatics, Quick Heal, ELGi, India Law LLP, MTAR, CleverTap.
- **Refuse or forbid visits:** JSA, Dentons Link Legal, Wheels India, Torrent Power, CDW, Endurance, Ace Micromatic, Euler Motors, Bacancy, Zepto, IndiaNIC; LawSikho's list (its robots.txt closes the address).
- **No reader possible or not built:** PeopleStrong (Amara Raja, Rane), RippleHire (LTM), Sense (Varroc), Kula (MoEngage), Zwayam (Persistent), iCIMS (QuisLex, Bridgenext), eazework (Lakshmikumaran), Trilegal's portal. Icertis lists no job in India on its public site.

## Third search, 1 January 2027

From the published job files of the same day: employers with a recent job in the wanted towns that were not watched yet. Each was read once with our own reader before it was added.

- **Added:** SuccessFactors 81, Greenhouse 69, Ashby 68, Teamtailor 56, SmartRecruiters 42, Oracle 37, Lever 31, Breezy 26, Recruitee 23, Phenom 9, Join 6, Eightfold 4, Personio 3. Among them ExxonMobil, Alstom, AGCO, Halliburton, Colgate-Palmolive, Berger Paints, Indian Hotels (Taj), Fortis, Dalmia Bharat, SBI Card, Varun Beverages, WNS, Lenskart, JCB India, Airwallex.
- **A better list of the same employer:** Arcadis, Bristol Myers Squibb, Fortive, Micron and Ralliant now through Eightfold, Mastercard and Alight through Phenom, Corning through SuccessFactors. Four of them had waited in Workday's long queue.
- **From files only** (`ats_index`): Amazon, Apple, Meta, Tesla, and the employers on BrassRing, Comeet, Dayforce, Gem, Jobvite, Paradox, Pinpoint, Recruiterbox, Recruiterflow, Taleo Business Edition, UKG, Y Combinator and Zoho Recruit.
- **Refuse programs (403 or 429), so out:** HSBC, Netflix, Fluor, Teva, CoStar, Insight, Forvia, Albemarle and Millennium on Eightfold. NVIDIA stays on Workday for the same reason. SixSense and PAMP forbid it in robots.txt.
- **Broken or unreachable that day:** JK Cement and Shapoorji Pallonji (certificate expired), Zeotap, EWOR, DAMAC, athenahealth's Phenom page, and old SuccessFactors addresses (Atlas Copco, Sony Pictures Networks, SPX Flow, Air Arabia, Vistance).
- **Files left out:** ADP, Paycom, Paycor, Paylocity (2 to 6 fitting jobs for 30 to 90 MB a day), ClearCompany, CATS.
- **Law:** Lawctopus forbids all programs in robots.txt. LawFoyer has posted nothing since 9 December and keeps the ads behind a login.
