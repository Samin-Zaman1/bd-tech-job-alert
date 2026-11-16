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
