"""Checks the CV reader (cv.py) on made-up CVs: text, .docx, years of experience, roles.

    py -m unittest tests.test_cv
"""

import datetime as dt
import io
import unittest
import zipfile

from jobalert import cv

TODAY = dt.date(2026, 12, 1)

FRONTEND_CV = """Rahim Uddin
Frontend Developer | Dhaka

SUMMARY
Frontend developer who builds fast React and Next.js apps.

EXPERIENCE
Frontend Developer, Acme Soft Ltd                      Jan 2024 – Present
- Built dashboards with React, Next.js, TypeScript and Tailwind CSS
- Wrote unit tests with Jest; state with Redux
Junior Web Developer, Pixel Labs                       03/2022 - 12/2023
- HTML, CSS, JavaScript, jQuery, WordPress themes

EDUCATION
B.Sc. in CSE, Dhaka University                         2017 – 2021

SKILLS
React, Next.js, TypeScript, JavaScript, HTML5, CSS3, Tailwind, Git, REST API
"""

FRESHER_CV = """Nusrat Jahan
Objective: an entry-level Data Analyst role.

Education
BSc in Statistics, Jahangirnagar University (2020 - 2024)

Projects
Sales dashboard in Power BI; SQL queries on a retail dataset; Python (pandas) cleaning; Excel pivot tables.

Skills
SQL, Excel, Power BI, Python, pandas, statistics
"""

NO_HEADINGS_CV = """Karim - DevOps Engineer at CloudCo (2019 - 2022), then SRE at Fintech BD (Jan 2022 - Nov 2026).
AWS, Docker, Kubernetes, Terraform, Linux, CI/CD with GitHub Actions. Studied at BUET university 2014 - 2018.
"""


def make_docx(text):
    paras = "".join(f"<w:p><w:r><w:t>{line}</w:t></w:r></w:p>" for line in text.splitlines())
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", f'<?xml version="1.0"?><w:document xmlns:w="x"><w:body>{paras}</w:body></w:document>')
    return buf.getvalue()


class ReadText(unittest.TestCase):
    def test_txt_and_docx(self):
        self.assertIn("React", cv.read_text(FRONTEND_CV.encode(), "cv.txt"))
        text = cv.read_text(make_docx(FRONTEND_CV), "cv.docx")
        self.assertIn("Frontend Developer, Acme Soft Ltd", text)
        self.assertEqual(cv.years_of_experience(text, TODAY), cv.years_of_experience(FRONTEND_CV, TODAY))

    def test_unreadable(self):
        for data, name in [(b"x", "cv.doc"), (b"x", "cv.png"), (b"not a zip", "cv.docx")]:
            with self.subTest(name=name):
                with self.assertRaises(cv.CVError):
                    cv.read_text(data, name)
        with self.assertRaises(cv.CVError):
            cv.analyze("too short")


class Analyze(unittest.TestCase):
    def test_frontend(self):
        r = cv.analyze(FRONTEND_CV, TODAY)
        self.assertEqual(r["roles"][0], "frontend")
        for skill in ("react", "nextjs", "typescript", "tailwind", "jest", "redux", "html_css", "git"):
            self.assertIn(skill, r["skills"])
        # Mar 2022 – Dec 2023 and Jan 2024 – Dec 2026 (now): 4 years 10 months; education not counted
        self.assertAlmostEqual(r["years"], 4.8, places=1)
        self.assertEqual(r["level"], "mid")

    def test_fresher_without_jobs(self):
        r = cv.analyze(FRESHER_CV, TODAY)
        self.assertIsNone(r["years"])  # 2020 – 2024 is a degree, not a job
        self.assertEqual(r["level"], "fresher")
        self.assertEqual(r["roles"][0], "data_analyst")
        for skill in ("sql", "excel", "power_bi", "python", "pandas", "statistics"):
            self.assertIn(skill, r["skills"])

    def test_no_headings(self):
        r = cv.analyze(NO_HEADINGS_CV, TODAY)
        # 2019 – 2022 and Jan 2022 – Nov 2026 overlap; the university line is left out
        self.assertAlmostEqual(r["years"], 7.9, places=1)
        self.assertEqual(r["level"], "senior")
        self.assertEqual(r["roles"][0], "devops")

    def test_stated_years(self):
        self.assertEqual(cv.years_of_experience("I have 3+ years of professional experience in QA.", TODAY), 3.0)

    def test_dates(self):
        for text, want in [("Jan 2023", (2023, 1)), ("Sept 2021", (2021, 9)), ("Mar'22", (2022, 3)),
                           ("06/2020", (2020, 6)), ("2019", (2019, 1)), ("Present", (2026, 12))]:
            with self.subTest(text=text):
                self.assertEqual(cv._month(text, TODAY), want)


if __name__ == "__main__":
    unittest.main()
