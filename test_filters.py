"""Checks the title filters in config.json against known QA job titles and look-alikes.

Run after editing config.json -> filters:
    py test_filters.py
"""

import json
import unittest

import sqa_jobs

# Software-testing titles kept wherever they're posted, even by a company with a non-tech name.
STRONG = [
    "SQA Engineer", "Jr. SQA Engineer", "S.Q.A Engineer", "Senior SQA Engineer (Automation)", "SQA Intern", "Trainee SQA",
    "QA Engineer", "Q.A. Engineer", "QA Automation Engineer", "Automation QA Engineer", "QA Analyst", "QA Lead",
    "QA Architect", "Manual QA Engineer", "QA Tester", "QA Intern", "QA Developer", "QA/SQA Engineer", "SQA/QA Engineer",
    "QE Engineer", "QE Lead",
    "Software Quality Assurance Engineer", "Software QA Engineer", "Software Test Engineer", "Software Tester",
    "Software Testing Engineer", "Software Quality Engineer", "Software Engineer in Test",
    "Software Development Engineer in Test", "Senior SDET", "SDET II",
    "Test Automation Engineer", "Automation Test Engineer", "Automation Tester", "Automated Testing Engineer",
    "Test Engineer", "Test Analyst", "Test Lead", "Test Manager", "Test Architect", "Testing Specialist", "Test Consultant",
    "Mobile App Tester", "Mobile QA Engineer", "Game Tester", "Game QA Tester", "API Tester", "API Test Engineer",
    "Performance Test Engineer", "Performance Tester", "Load Testing Engineer", "Security Tester", "Web Tester",
    "Website Tester", "UI Tester", "Functional Tester", "Regression Tester", "E2E Test Engineer", "End-to-End Tester",
    "Usability Tester", "Accessibility Tester", "Localization Tester", "Beta Tester", "Bug Tester", "Android Tester",
    "iOS QA Engineer", "Data QA Engineer", "ETL Tester", "Blockchain QA Engineer", "Embedded Test Engineer",
    "Firmware Test Engineer",
    "Playwright Tester", "Playwright Automation Engineer", "Selenium Automation Engineer", "Cypress Engineer",
    "Appium Mobile Automation", "Katalon Tester", "JMeter Performance Engineer", "WebdriverIO Engineer",
    "Robot Framework Developer", "ISTQB Certified Tester",
    "UAT Analyst", "UAT Tester", "Quality Assurance Engineer", "Quality Assurance Analyst",
    "Quality Assurance Automation Engineer", "Quality Engineer (Automation)", "Quality Engineering - Software",
    # related titles the searches now ask for
    "Test Developer", "Test Automation Developer", "Software Developer in Test", "Engineer in Test",
    "QA Engineer Intern", "SQA Engineer (Junior)", "Quality Engineer - QA", "Senior SQA Engineer",
]

# Vague titles: kept at a software company or on a company careers page, dropped elsewhere.
WEAK = [
    "QA Executive", "Quality Assurance Executive", "QA Specialist", "QA Officer", "QA Manager", "Quality Engineer",
    "Quality Analyst", "Tester", "Testing Executive", "QC Engineer", "Automation Engineer",
    "Quality Engineering Specialist", "Junior Automation Engineer",
]

# Look-alikes from manufacturing, labs, call centers and industrial automation.
DROP = [
    ("QA Executive", "Acme Garments Ltd"), ("Quality Assurance Officer", "Rahim Textiles"),
    ("QA Manager", "Square Pharmaceuticals"), ("QA Executive", "Acme Group"), ("Quality Controller", "Acme Fashions"),
    ("Asst. QC Engineer", "BOF Korea and Bangladesh Ltd."), ("Assistant Testing Engineer (Dhaka EPZ Lab)", "Bureau Veritas"),
    ("Lab Test Engineer", "Intertek"), ("Test Engineer (Electrical)", "Siemens"), ("Fabric Tester", "Acme Knit"),
    ("Automation Engineer (PLC/SCADA)", "Acme Tech"), ("Industrial Automation Engineer", "ABB"),
    ("Quality Analyst - Call Center", "Genex Infosys"), ("QA/QC Engineer (Civil)", "Acme Builders"),
    ("Python Automation Intern", "Marive"), ("Marketing Automation Specialist", "Acme Digital"),
    ("Water Testing Officer", "WASA"), ("Quality Control (QC) Officer", "Munshi HR Solutions Limited"),
    ("Quality Assurance Rater - Spanish (ES)", "TELUS Digital"), ("QA & Source Inspection", "micro1"),
    ("QA Inspector", "Acme Tech"),
]


# filters.skip_level: seniority you don't want (checked separately; the lists above ignore it).
SKIPPED_LEVELS = ["QA Manager", "Senior QA Manager - Fully Remote", "Head of QA", "Director of Quality Engineering"]
KEPT_LEVELS = ["SQA Engineer", "Senior SQA Engineer", "QA Automation Engineer II", "Mid-Level SQA Engineer",
               "QA Lead", "SQA Intern", "Junior SQA Engineer", "Jr. QA Engineer", "QA Tester Entry Level",
               "Associate SQA Engineer"]


class TitleFilters(unittest.TestCase):
    cfg = sqa_jobs.load_config()
    no_levels = {**cfg, "filters": {**cfg["filters"], "skip_level": ""}}

    def kept(self, title, company, **extra):
        return sqa_jobs.is_sqa(self.no_levels, {"title": title, "company": company, **extra})

    def test_skipped_levels(self):
        for title in SKIPPED_LEVELS:
            with self.subTest(title=title):
                self.assertFalse(sqa_jobs.is_sqa(self.cfg, {"title": title, "company": "Acme Software Ltd"}))
        for title in KEPT_LEVELS:
            with self.subTest(title=title):
                self.assertTrue(sqa_jobs.is_sqa(self.cfg, {"title": title, "company": "Acme Software Ltd"}))

    def test_strong_titles_always_kept(self):
        for title in STRONG:
            with self.subTest(title=title):
                self.assertTrue(self.kept(title, "Acme Group"))

    def test_weak_titles_kept_at_software_companies(self):
        for title in WEAK:
            with self.subTest(title=title):
                self.assertTrue(self.kept(title, "Acme Software Ltd"))
                self.assertTrue(self.kept(title, "Acme Group", tech=True))  # company careers page
                self.assertTrue(self.kept(title, "Acme Group", category=self.cfg["bdjobs"]["it_category_ids"][0]))

    def test_look_alikes_dropped(self):
        for title, company in DROP:
            with self.subTest(title=title, company=company):
                self.assertFalse(self.kept(title, company))


class MaxYears(unittest.TestCase):
    """config.json's own limit: 4-year roles are kept (ranked lower by fit), 5+ are dropped."""
    cfg = sqa_jobs.load_config()

    def test_limit(self):
        self.assertTrue(sqa_jobs.experience_ok(self.cfg, {"experience": "At least 4 years"}))
        self.assertTrue(sqa_jobs.experience_ok(self.cfg, {"experience": "4+ years"}))
        self.assertFalse(sqa_jobs.experience_ok(self.cfg, {"experience": "At least 5 years"}))
        score, terms = sqa_jobs.fit_score(self.cfg, {"experience": "4+ years"})
        self.assertIn("4 years asked", terms)
        self.assertNotIn("4 years asked", sqa_jobs.fit_score(self.cfg, {"experience": "2 to 4 years"})[1])


class NewSources(unittest.TestCase):
    """Parsing of the skill.jobs and NextJobz pages, on trimmed copies of their markup."""

    def test_nextjobz_card(self):
        body = ('<p>11 Jobs Found</p><a class="x" href="/jobs/qa-engineer-sky-soft-limited-dhaka-IJOB202677622">'
                '<h3>QA Engineer (Sky Soft Limited)</h3><p>JSK Group</p><svg><path/></svg><span>2+ years</span>'
                '<span>Full-time</span><span>Dhaka</span><span>Negotiable</span><span>Software testing</span>'
                '<span>Quality Assurance</span><span>Deadline</span><span>25 Nov, 2026</span></a><footer>About</footer>')
        cards = list(sqa_jobs._nextjobz_cards(body))
        self.assertEqual(len(cards), 1)
        path, jid, parts = cards[0]
        self.assertEqual(jid, "IJOB202677622")
        self.assertEqual(parts, ["QA Engineer (Sky Soft Limited)", "JSK Group", "2+ years", "Full-time", "Dhaka",
                                 "Negotiable", "Software testing", "Quality Assurance", "Deadline", "25 Nov, 2026"])
        self.assertEqual(sqa_jobs._date_iso(parts[-1], "%d %b, %Y"), "2026-11-25")
        for kind in ("Full-time", "On-Site", "Remote", "Internship"):
            self.assertRegex(kind, sqa_jobs._NJ_TYPE)

    def test_next_payload(self):
        jobs = [{"slug": "qa-engineer-intern-kaizenext-hX1", "title": "QA Engineer Intern (Kaizenext)"}]
        chunk = json.dumps(json.dumps({"initialJobs": jobs}))[1:-1]  # escaped like a JS string, as on the page
        body = f'<script>self.__next_f.push([1,"{chunk}"])</script>'
        self.assertEqual(sqa_jobs._next_value(sqa_jobs._next_payload(body), "initialJobs"), jobs)


class ExperienceBand(unittest.TestCase):
    def test_bands(self):
        cases = [({"experience": "Mid-level · 1+ years", "title": "QA Engineer"}, ("junior", 1)),
                 ({"experience": "At least 3 years", "title": "SQA Engineer"}, ("mid", 3)),
                 ({"experience": "Senior · 4+ years", "title": "QA Engineer"}, ("experienced", 4)),
                 ({"experience": "", "title": "SQA Intern"}, ("junior", None)),
                 ({"experience": "Any", "title": "QA Tester"}, ("junior", None)),
                 ({"experience": "Mid-level, Entry-level", "title": "QA"}, ("junior", None)),
                 ({"experience": "middle", "title": "QA Engineer"}, ("mid", None)),
                 ({"experience": "", "title": "Senior QA Engineer"}, ("experienced", None)),
                 ({"experience": "Entry-level", "title": "TEST LEAD - 2025-GRU"}, ("experienced", None)),
                 ({"experience": "Full-time", "title": "QA Automation Engineer"}, ("", None))]
        for job, want in cases:
            with self.subTest(job=job):
                self.assertEqual(sqa_jobs.experience_band(job), want)


class LinkedInRotation(unittest.TestCase):
    """linkedin.extra_searches take turns, extra_per_run per half-day, so each comes round every few days."""

    def test_every_search_comes_round(self):
        import datetime as dt
        li = {"extra_searches": [f"k{i}" for i in range(15)], "extra_per_run": 4}
        seen, start = set(), dt.datetime(2026, 11, 29, 9)
        for run in range(4):  # 9 AM and 9 PM for two days
            batch = sqa_jobs.linkedin_extra_searches(li, start + dt.timedelta(hours=12 * run))
            self.assertEqual(len(batch), 4)
            seen.update(batch)
        self.assertEqual(seen, set(li["extra_searches"]))

    def test_small_lists(self):
        self.assertEqual(sqa_jobs.linkedin_extra_searches({"extra_searches": ["SQA"], "extra_per_run": 4}), ["SQA"])
        self.assertEqual(sqa_jobs.linkedin_extra_searches({}), [])


class LinkedInJobCards(unittest.TestCase):
    """Cards from the logged-in job search (linkedin_posts.parse_job_card), as their text reads."""

    def test_verified_card(self):
        import linkedin_posts
        text = ("Senior QA Engineer (Verified job)\nSenior QA Engineer \n\nAltura\n\nDhaka (Remote)\n\n"
                "Posted 2 weeks ago\n2 weeks ago\n\n · \n\nEasy Apply")
        job = linkedin_posts.parse_job_card("4496256862", text)
        self.assertEqual((job["id"], job["title"], job["company"], job["location"], job["work_mode"]),
                         ("linkedin:4496256862", "Senior QA Engineer", "Altura", "Dhaka", "remote"))
        self.assertEqual(job["url"], "https://www.linkedin.com/jobs/view/4496256862")
        self.assertTrue(job["posted"])

    def test_plain_card(self):
        import linkedin_posts
        job = linkedin_posts.parse_job_card("4484817361", "SQA Engineer \n\nAcme Soft\n\nDhaka, Bangladesh (On-site)\n\nViewed")
        self.assertEqual((job["title"], job["company"], job["location"], job["work_mode"], job["posted"]),
                         ("SQA Engineer", "Acme Soft", "Dhaka, Bangladesh", "onsite", ""))
        job = linkedin_posts.parse_job_card("1", "QA Analyst\nAcme Soft\nBangladesh (Hybrid)")
        self.assertEqual((job["location"], job["work_mode"]), ("Bangladesh", "hybrid"))

    def test_bad_cards(self):
        import linkedin_posts
        self.assertIsNone(linkedin_posts.parse_job_card("abc", "SQA Engineer\nAcme\nDhaka"))
        self.assertIsNone(linkedin_posts.parse_job_card("1", "SQA Engineer"))

    def test_keywords_take_turns(self):
        import datetime as dt
        import linkedin_posts
        opts = {"keywords": [f"k{i}" for i in range(27)], "per_run": 8}
        seen, start = set(), dt.datetime(2026, 12, 6, 9)
        for run in range(4):
            batch = linkedin_posts.jobs_this_run(opts, start + dt.timedelta(hours=12 * run))
            self.assertEqual(len(batch), 8)
            seen.update(batch)
        self.assertEqual(seen, set(opts["keywords"]))
        self.assertEqual(linkedin_posts.jobs_this_run({"keywords": ["SQA"], "per_run": 8}), ["SQA"])


class Experience(unittest.TestCase):
    """filters.max_years (3): entry-level up to 3 years is kept, more is dropped, unstated is kept."""
    cfg = {"filters": {"max_years": 3}}
    KEPT = [
        {"experience": "At least 1 year"}, {"experience": "2 to 3 years"}, {"experience": "At least 3 years"},
        {"experience": "2 to 5 years"},  # the minimum counts
        {"experience": "Entry-level"}, {"experience": "Mid-level, Entry-level"}, {"experience": "Mid-level"},
        {"experience": ""}, {"experience": "Apply: career@pridesys.com"},
        {"title": "Senior SQA Engineer"},  # a title alone doesn't say how many years
        {"text": "You have 3+ years of experience in QA; 5+ years of automation experience is a plus."},
        {"text": "Founded 20 years ago, with 25 years of experience serving clients."},
        {"text": "2-4 years of hands-on testing experience."},
    ]
    DROPPED = [
        {"experience": "At least 5 years"}, {"experience": "4 to 6 years"}, {"experience": "Senior"},
        {"experience": "Senior, Manager"},
        {"text": "We need 5+ years of experience in software testing."},
        {"text": "Requirements: at least 4 years in QA automation."},
        {"post_text": "Minimum 6 years of QA experience required."},
    ]

    def test_kept(self):
        for job in self.KEPT:
            with self.subTest(job=job):
                self.assertTrue(sqa_jobs.experience_ok(self.cfg, job))

    def test_dropped(self):
        for job in self.DROPPED:
            with self.subTest(job=job):
                self.assertFalse(sqa_jobs.experience_ok(self.cfg, job))


class Salary(unittest.TestCase):
    """salary_usd: the top of the range per year in USD, so pay in different currencies can be ordered."""

    def test_amounts(self):
        cases = [
            ("Tk. 50000 - 60000 (Monthly)", 5904),  # 60,000 × 12 × 0.0082
            ("Tk. 20,000–25,000", 2460),  # skill.jobs: taka with no period is monthly
            ("35000", 3444),  # a bare number: taka a month
            ("USD 40,000–85,000 / annual", 85000),
            ("USD 500–1,000 / monthly", 12000),
            ("USD 35–40 / hourly", 83200),
            ("EUR 1,500–2,000 / monthly", 25920),
            ("$90,000", 90000),
        ]
        for salary, usd in cases:
            with self.subTest(salary=salary):
                self.assertEqual(sqa_jobs.salary_usd(salary), usd)

    def test_no_amount(self):
        for salary in ("", "--", "Negotiable", "XYZ 5,000 / monthly"):
            with self.subTest(salary=salary):
                self.assertIsNone(sqa_jobs.salary_usd(salary))

    def test_bare_number_on_global_board(self):
        """A bare number is taka a month only on the Bangladesh board; on the Global board it has no currency."""
        self.assertIsNone(sqa_jobs.salary_usd("35000", "global"))
        self.assertEqual(sqa_jobs.salary_usd("USD 40,000–85,000 / annual", "global"), 85000)


class GlobalBoard(unittest.TestCase):
    """Who may apply to a remote job, and the level filter that applies only to the Global board."""
    cfg = sqa_jobs.load_config()

    def test_open_to_bangladesh(self):
        for restriction in ("", "Worldwide", "Anywhere in the world", "APAC", "Asia", "South Asia", "Asia-Pacific",
                            "Bangladesh, India, Pakistan", "International", "UTC+6", "GMT +06:00 to GMT +10:00",
                            "Remote - Global"):
            with self.subTest(restriction=restriction):
                self.assertEqual(sqa_jobs.eligibility(restriction)[1], 1)

    def test_restricted(self):
        for restriction in ("United States", "USA, Canada", "EMEA", "Europe", "LATAM", "UTC+1", "GMT+5:30",
                            "Germany (m/f/d)"):
            with self.subTest(restriction=restriction):
                label, open_to_bd = sqa_jobs.eligibility(restriction)
                self.assertEqual((label, open_to_bd), (restriction, 0))

    def test_not_stated(self):
        """A source that doesn't say who may apply: kept, labelled as such, and counted as open."""
        self.assertEqual(sqa_jobs.eligibility(sqa_jobs.NOT_STATED), ("Not stated", 1))

    def test_countries_label(self):
        self.assertEqual(sqa_jobs._countries_label(["Spain", "France", "Spain", ""]), "Spain, France")
        self.assertEqual(sqa_jobs._countries_label(["Spain", "France", "Poland", "Germany", "Italy"]),
                         "Spain, France, Poland +2 more")
        self.assertEqual(sqa_jobs.eligibility(sqa_jobs._countries_label(["Serbia", "Poland"])), ("Serbia, Poland", 0))
        # a long list is shortened rather than cut off, and Bangladesh late in it still counts
        many = ", ".join(["Afghanistan", "Albania", "Algeria"] + [f"Country {i}" for i in range(20)] + ["Bangladesh"])
        self.assertEqual(sqa_jobs.eligibility(many), ("Afghanistan, Albania, Algeria +21 more", 1))

    def test_vague_titles_need_software_words_on_global(self):
        """Remote boards carry every industry, so a weak title there needs a software-testing description."""
        kept = [("QA Specialist", "Write test cases and log bugs in Jira for our web app."),
                ("Quality Assurance Analyst", "Run regression tests before each release.")]
        dropped = [("Pharmacy QA Specialist", "Review prescriptions for accuracy."),
                   ("Quality Assurance & Administrative Coordinator", "Review call notes and schedule visits."),
                   ("Physician Advisory Services QA Specialist", "Audit physician reviews."),
                   ("Penetration Tester", "Find vulnerabilities in web apps and APIs."),
                   ("Testing Psychologist - Contract", "Administer assessments."),
                   ("Quality Assurance Analyst RCM", "Audit claims in our billing software before each release."),
                   ("Quality Engineer", "Reduce manufacturing defects on the assembly line using agile methods.")]
        for title, text in kept:
            with self.subTest(title=title):
                self.assertTrue(sqa_jobs.is_sqa(self.cfg, {"title": title, "company": "Acme", "tech": True,
                                                           "region": "global", "text": text}))
        for title, text in dropped:
            with self.subTest(title=title):
                self.assertFalse(sqa_jobs.is_sqa(self.cfg, {"title": title, "company": "Acme", "tech": True,
                                                            "region": "global", "text": text}))
        # a software company's name, or a Portuguese/Spanish testing title, is enough on its own
        for title, company in (("Quality Assurance Analyst", "Hooli Software"), ("Test Analyst", "Axiom Technologies"),
                               ("Analista de Testes e QA Júnior", "Evoluservices"),
                               ("Engenheiro(a) de Teste de Software Pleno (QA)", "SoftExpert"),
                               ("Backend QA", "Drepp"), ("Analista QA", "Astra Group")):
            with self.subTest(title=title):
                self.assertTrue(sqa_jobs.is_sqa(self.cfg, {"title": title, "company": company, "region": "global",
                                                           "text": "Únete a nuestro equipo."}))
        # strong titles don't need it, and jobs without a description fall back to the old rule
        self.assertTrue(sqa_jobs.is_sqa(self.cfg, {"title": "QA Engineer", "company": "Acme", "region": "global",
                                                   "text": "Join our team."}))
        self.assertTrue(sqa_jobs.is_sqa(self.cfg, {"title": "QA Specialist", "company": "Acme", "tech": True,
                                                   "region": "global"}))

    def test_senior_titles_skipped_only_on_global(self):
        for title in ("Senior QA Engineer", "Sr. SDET", "QA Lead", "Staff Software Engineer in Test",
                      "Principal Test Engineer", "Test Architect"):
            with self.subTest(title=title):
                self.assertTrue(sqa_jobs.global_title_skipped(self.cfg, {"title": title, "region": "global"}))
                self.assertFalse(sqa_jobs.global_title_skipped(self.cfg, {"title": title, "region": "bd"}))
        for title in ("QA Engineer", "Junior QA Automation Engineer", "SDET II", "Mid-level QA Analyst",
                      "Software Engineer in Test", "QA Engineer (Playwright)"):
            with self.subTest(title=title):
                self.assertFalse(sqa_jobs.global_title_skipped(self.cfg, {"title": title, "region": "global"}))

    def test_senior_title_kept_when_years_fit(self):
        job = {"title": "Senior Software QA Engineer (Manual Testing)", "region": "global",
               "text": "At least 4 years of experience in using manual testing techniques"}
        self.assertFalse(sqa_jobs.global_title_skipped(self.cfg, job))
        self.assertTrue(sqa_jobs.global_title_skipped(self.cfg, {**job, "text": "7+ years of relevant experience"}))

    def test_years_from_description_are_kept_with_the_job(self):
        """A "Senior"-tagged posting asking for 3+ years passes; once stored (without its description)
        it must still pass, so the years go into its experience field."""
        job = {"title": "QA Engineer", "region": "global", "experience": "Senior",
               "text": "You have 3+ years of experience in test automation."}
        self.assertTrue(sqa_jobs.experience_ok(self.cfg, job))
        stored = {k: v for k, v in sqa_jobs.note_years_asked(dict(job)).items() if k != "text"}
        self.assertEqual(stored["experience"], "Senior · 3+ years")
        self.assertTrue(sqa_jobs.experience_ok(self.cfg, stored))
        self.assertEqual(sqa_jobs.note_years_asked({"experience": "2 to 4 years", "text": "1 year of experience"})
                         ["experience"], "2 to 4 years")  # a stated field wins and is left as is

    def test_cv_fit_terms(self):
        score, terms = sqa_jobs.fit_score(self.cfg, {"title": "QA Engineer", "text":
                                                     "Jest and Playwright, write test plans, 2-4 years of experience"})
        for label in ("Jest/Vitest", "Playwright", "Test planning", "Junior/mid level"):
            self.assertIn(label, terms)


class Duplicates(unittest.TestCase):
    """dup_key: one job seen on two sources, or reposted, is tracked once."""
    SAME = [
        (("Ubuntu Linux Kernel Test Engineer", "Canonical"), ("Ubuntu Linux Kernel Test Engineer", "Canonical Ltd.")),
        (("QA Engineer", "Halborn"), ("QA Engineer (Remote locations)", "Halborn")),
        (("QA Engineer [Remote]", "CyberArrow"), ("QA Engineer", "CyberArrow")),
        (("Sr. SQA Engineer", "Acme Software Ltd"), ("Senior SQA Engineer", "Acme Software Limited")),
        (("QA Automation Engineer (m/f/d)", "zvoove"), ("QA Automation Engineer", "zvoove GmbH")),
        (("QA Engineer | Remote - Contract", "Xperteez Technology"), ("QA Engineer", "Xperteez Technology")),
        (("Binance Accelerator Program - QA (Web3)", "Binance (Lever)"), ("Binance Accelerator Program - QA (Web3)", "Binance")),
        (("Senior Software QA Engineer (Manual Testing)", "CoverGo"), ("Senior Software QA Engineer (Manual Testing)", "CoverGo | Insurtech")),
    ]
    DIFFERENT = [
        (("QA Engineer", "Novacard"), ("Senior QA Engineer", "Novacard")),
        (("QA Engineer", "Nitka"), ("QA Engineer", "Halborn")),
        (("QA Automation Engineer", "TransPerfect"), ("QA Manual Engineer", "TransPerfect")),
        (("QA Engineer (Unity Team)", "Infomediji"), ("QA Engineer", "Infomediji")),
    ]

    def test_same_job(self):
        for a, b in self.SAME:
            with self.subTest(a=a, b=b):
                self.assertEqual(sqa_jobs.dup_key(*a), sqa_jobs.dup_key(*b))

    def test_different_jobs(self):
        for a, b in self.DIFFERENT:
            with self.subTest(a=a, b=b):
                self.assertNotEqual(sqa_jobs.dup_key(*a), sqa_jobs.dup_key(*b))

    def test_reposter_copies(self):
        match = sqa_jobs._dedup_index(["nextjobz"])
        job = lambda i, title, company, region="bd": {"id": i, "title": title, "company": company, "region": region}
        self.assertIsNone(match(job("1", "Senior QA Engineer", "Newgen Technology Limited")))
        self.assertIsNone(match(job("2", "Senior QA Engineer", "Novacard", "global")))
        self.assertEqual(match(job("3", "Senior QA Engineer", "nextjobz")), "1")  # same board only
        self.assertIsNone(match(job("4", "Playwright Tester", "nextjobz")))  # nothing to copy: kept
        self.assertIsNone(match(job("5", "Senior QA Engineer", "Other Co")))  # two real companies stay apart

    def test_apply_email(self):
        match = sqa_jobs._dedup_index()
        job = lambda i, title, company, experience="", salary="": {
            "id": i, "title": title, "company": company, "experience": experience, "salary": salary}
        self.assertIsNone(match(job("1", "Software Quality Assurance Engineer", "Pridesys IT Limited", "2 to 5 years")))
        # posts by other accounts, worded differently, with the company's email
        self.assertEqual(match(job("2", "QA engineers", "Talent Search", "Apply: career@pridesys.com")), "1")
        self.assertEqual(match(job("3", "SQA IT", "SQA IT", "Apply: career@pridesys.com")), "1")
        # same inbox, different level: another job
        self.assertIsNone(match(job("4", "Senior SQA Engineer", "Someone", "Apply: career@pridesys.com")))
        self.assertEqual(match(job("5", "Sr. QA Engineer", "Someone Else", "Apply: CAREER@pridesys.com")), "4")
        # free mail says nothing about the company
        self.assertIsNone(match(job("6", "SQA Engineer", "Gmail Poster", "Apply: hr.jobs@gmail.com")))
        self.assertIsNone(match(job("7", "QA Tester", "Another Poster", "Apply: careers@gmail.com")))
        self.assertEqual(match(job("8", "QA Engineer", "Third Poster", "Apply: hr.jobs@gmail.com")), "6")

    def test_apply_email_ruled_out_by_salary_or_experience(self):
        match = sqa_jobs._dedup_index()
        job = lambda i, experience="", salary="": {
            "id": i, "title": "SQA Engineer", "company": f"Poster {i}", "experience": experience, "salary": salary}
        self.assertIsNone(match(job("1", "Apply: hr@acmesoft.com 2 years", "Tk. 30000 - 40000")))
        self.assertIsNone(match(job("2", "Apply: hr@acmesoft.com 6 years")))  # experience clearly differs
        self.assertIsNone(match(job("3", "Apply: hr@acmesoft.com 2 years", "Tk. 80000 - 90000")))  # salary doesn't overlap
        self.assertEqual(match(job("4", "Apply: hr@acmesoft.com", "35000")), "1")


if __name__ == "__main__":
    unittest.main()
