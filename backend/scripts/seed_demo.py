"""Fill a local database with realistic demo data for the mid-year evaluation (#207).

    uv run python scripts/seed_demo.py --reset

It makes 4 made-up companies with 24 jobs, their recruiters, 6 referrers, 8
candidates with CVs, connections, and Recommendations and Referrals in every
state (waiting, submitted, declined, withdrawn, and answered by the company).

The data goes in through the application's own API, run in this process, so the
same rules apply as for a real person: limits, duplicate and spam checks, work
email verification. Nothing is inserted behind the application's back, and no
email is sent (the verification codes are read from a recording sender).

`--reset` is required and EMPTIES the users and companies tables first (and with
them everything that belongs to them). Without it the script refuses to run, so
it can never wipe a database by accident. It also refuses with APP_ENV=production.
Every account gets the same password, DEMO_PASSWORD below. See docs/DEMO.md.
"""

import argparse
import asyncio
import logging
import re
import struct
import sys
import zlib
from dataclasses import dataclass, field
from pathlib import Path

# So `app` imports when this is run from backend/ as a script.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app.core.config import get_settings
from app.core.database import SessionLocal, engine
from app.core.email import get_email_sender
from app.core.rate_limit import RateLimiter, get_rate_limiter
from app.main import app
from app.modules.profiles.models import onboarding_step_count

DEMO_PASSWORD = "Demo12345!"  # noqa: S105 - the same made-up password for every demo account
API = "/api/v1"


# --- the data -------------------------------------------------------------------


@dataclass
class Company:
    key: str
    name: str
    domain: str  # the made-up site; work emails are @domain
    size: str
    industry: str
    city: str
    owner: str  # key of the person who creates it
    interviewer: str | None = None


COMPANIES = [
    Company("nexa", "Nexa Labs", "nexalabs-demo.com", "51-200", "software", "Lahore", "sana"),
    Company(
        "paybridge",
        "Paybridge",
        "paybridge-demo.com",
        "201-1000",
        "fintech",
        "Karachi",
        "bilal",
        "hamza",
    ),
    Company(
        "cartwheel", "Cartwheel", "cartwheel-demo.com", "51-200", "ecommerce", "Islamabad", "hira"
    ),
    Company("teleflow", "Teleflow", "teleflow-demo.com", "1000+", "telecom", "Islamabad", "usman"),
]


@dataclass
class Job:
    key: str
    company: str
    title: str
    level: str
    job_type: str
    mode: str
    city: str
    pay: tuple[int, int] | None
    skills: list[str]
    about: str  # what the role is for
    bonus: bool = False
    state: str = "open"  # open, draft or closed


JOBS = [
    # Nexa Labs
    Job(
        "nexa-backend",
        "nexa",
        "Backend Engineer (Python)",
        "junior",
        "full_time",
        "hybrid",
        "Lahore",
        (250_000, 400_000),
        ["Python", "Django", "PostgreSQL", "Docker", "REST API"],
        "building the services behind our scheduling product",
        bonus=True,
    ),
    Job(
        "nexa-fullstack",
        "nexa",
        "Full-Stack Developer",
        "mid",
        "full_time",
        "remote",
        "Lahore",
        (220_000, 350_000),
        ["React", "Node.js", "TypeScript", "PostgreSQL"],
        "shipping customer-facing features from the database to the screen",
    ),
    Job(
        "nexa-frontend",
        "nexa",
        "Junior Frontend Developer",
        "junior",
        "full_time",
        "on_site",
        "Lahore",
        (120_000, 180_000),
        ["React", "JavaScript", "CSS", "Git"],
        "turning designs into fast, accessible pages",
    ),
    Job(
        "nexa-devops",
        "nexa",
        "DevOps Engineer",
        "senior",
        "full_time",
        "hybrid",
        "Lahore",
        (450_000, 650_000),
        ["AWS", "Docker", "Kubernetes", "Terraform"],
        "keeping releases fast and the platform reliable",
    ),
    Job(
        "nexa-intern",
        "nexa",
        "Software Engineering Intern",
        "intern",
        "internship",
        "on_site",
        "Lahore",
        (40_000, 60_000),
        ["Python", "JavaScript", "Git"],
        "learning on a real team and shipping small fixes in your first month",
    ),
    Job(
        "nexa-qa",
        "nexa",
        "QA Automation Engineer",
        "mid",
        "full_time",
        "hybrid",
        "Lahore",
        None,
        ["Python", "Selenium", "Pytest"],
        "automating tests for every release",
        state="draft",
    ),
    # Paybridge
    Job(
        "pay-backend",
        "paybridge",
        "Senior Backend Engineer",
        "senior",
        "full_time",
        "hybrid",
        "Karachi",
        (600_000, 850_000),
        ["Python", "FastAPI", "PostgreSQL", "Redis", "AWS"],
        "designing the payment services that move money for thousands of merchants",
    ),
    Job(
        "pay-data",
        "paybridge",
        "Data Engineer",
        "mid",
        "full_time",
        "hybrid",
        "Karachi",
        (350_000, 500_000),
        ["Python", "SQL", "Airflow", "Pandas"],
        "building the pipelines that feed our risk and finance reports",
        bonus=True,
    ),
    Job(
        "pay-mobile",
        "paybridge",
        "React Native Developer",
        "mid",
        "full_time",
        "remote",
        "Karachi",
        (300_000, 450_000),
        ["React Native", "JavaScript", "TypeScript"],
        "growing our mobile wallet used on both Android and iOS",
    ),
    Job(
        "pay-risk",
        "paybridge",
        "Risk Analyst",
        "junior",
        "full_time",
        "on_site",
        "Karachi",
        (150_000, 220_000),
        ["SQL", "Excel", "Statistics"],
        "spotting unusual transactions and tuning the rules that catch them",
    ),
    Job(
        "pay-product",
        "paybridge",
        "Product Manager",
        "senior",
        "full_time",
        "hybrid",
        "Karachi",
        (500_000, 750_000),
        ["Product Management", "Agile", "SQL"],
        "owning the roadmap for merchant onboarding from idea to launch",
    ),
    Job(
        "pay-payments",
        "paybridge",
        "Backend Engineer (Payments)",
        "mid",
        "full_time",
        "hybrid",
        "Karachi",
        (320_000, 480_000),
        ["Python", "PostgreSQL", "REST API"],
        "maintaining the settlement services",
        state="closed",
    ),
    # Cartwheel
    Job(
        "cart-fullstack",
        "cartwheel",
        "Full-Stack Engineer",
        "mid",
        "full_time",
        "hybrid",
        "Islamabad",
        (240_000, 380_000),
        ["React", "Node.js", "MongoDB", "TypeScript"],
        "building the storefront and seller tools used every day",
    ),
    Job(
        "cart-frontend",
        "cartwheel",
        "Senior Frontend Engineer",
        "senior",
        "full_time",
        "remote",
        "Islamabad",
        (400_000, 600_000),
        ["React", "TypeScript", "Next.js", "CSS"],
        "leading the performance and design system work on our storefront",
    ),
    Job(
        "cart-ml",
        "cartwheel",
        "Machine Learning Engineer",
        "mid",
        "full_time",
        "hybrid",
        "Islamabad",
        (350_000, 550_000),
        ["Python", "Machine Learning", "Pandas", "scikit-learn"],
        "improving product search and recommendations with real shopping data",
        bonus=True,
    ),
    Job(
        "cart-support",
        "cartwheel",
        "Customer Support Associate",
        "junior",
        "full_time",
        "on_site",
        "Islamabad",
        (70_000, 100_000),
        ["Communication", "Problem Solving"],
        "helping buyers and sellers solve problems quickly and kindly",
    ),
    Job(
        "cart-growth",
        "cartwheel",
        "Growth Marketing Intern",
        "intern",
        "internship",
        "on_site",
        "Islamabad",
        (30_000, 50_000),
        ["SEO", "Analytics", "Content Writing"],
        "running small experiments that bring new shoppers to the store",
    ),
    Job(
        "cart-analyst",
        "cartwheel",
        "Data Analyst",
        "mid",
        "full_time",
        "hybrid",
        "Islamabad",
        None,
        ["SQL", "Excel", "Tableau"],
        "turning sales data into decisions",
        state="draft",
    ),
    # Teleflow
    Job(
        "tele-platform",
        "teleflow",
        "Platform Engineer",
        "senior",
        "full_time",
        "hybrid",
        "Islamabad",
        (500_000, 750_000),
        ["Kubernetes", "Linux", "Go", "Prometheus"],
        "running the internal platform that every product team deploys on",
    ),
    Job(
        "tele-backend",
        "teleflow",
        "Backend Developer",
        "mid",
        "full_time",
        "on_site",
        "Islamabad",
        (280_000, 420_000),
        ["Go", "PostgreSQL", "Docker"],
        "writing the services behind billing and usage reports",
    ),
    Job(
        "tele-network",
        "teleflow",
        "Network Operations Engineer",
        "junior",
        "full_time",
        "on_site",
        "Islamabad",
        (130_000, 190_000),
        ["Networking", "Linux", "Troubleshooting"],
        "monitoring the network and fixing faults before customers notice",
    ),
    Job(
        "tele-bi",
        "teleflow",
        "BI Analyst",
        "mid",
        "full_time",
        "hybrid",
        "Islamabad",
        (250_000, 380_000),
        ["SQL", "Power BI", "Excel"],
        "building dashboards the operations team checks every morning",
    ),
    Job(
        "tele-intern",
        "teleflow",
        "Engineering Intern",
        "intern",
        "internship",
        "on_site",
        "Islamabad",
        (40_000, 60_000),
        ["Python", "Linux"],
        "supporting the platform team and learning how a large network runs",
    ),
    Job(
        "tele-security",
        "teleflow",
        "Security Engineer",
        "senior",
        "full_time",
        "hybrid",
        "Islamabad",
        (550_000, 800_000),
        ["Security", "Linux", "Python"],
        "reviewing our services and fixing what we find",
        state="closed",
    ),
]


@dataclass
class Person:
    key: str
    name: str
    role: str  # recruiter, referrer or candidate
    email: str = ""
    # candidates
    headline: str = ""
    bio: str = ""
    city: str = ""
    university: str = ""
    uni_domain: str = ""
    degree: str = ""
    grad_year: int | None = None
    skills: list[str] = field(default_factory=list)
    primary_role: str | None = None
    desired: list[str] = field(default_factory=list)
    mode: str | None = None
    pay: tuple[int, int] | None = None
    summary: str = ""
    experience: list[tuple[str, str, str, str | None, list[str]]] = field(default_factory=list)
    # referrers
    company: str = ""
    job_title: str = ""
    team: str = ""
    teams: list[str] = field(default_factory=list)
    limit: int = 5


def _email(name: str, domain: str) -> str:
    return name.lower().replace(" ", ".") + "@" + domain


PEOPLE = [
    # Recruiters: owners, then interviewers
    Person("sana", "Sana Malik", "recruiter", company="nexa"),
    Person("bilal", "Bilal Ahmed", "recruiter", company="paybridge"),
    Person("hira", "Hira Siddiqui", "recruiter", company="cartwheel"),
    Person("usman", "Usman Tariq", "recruiter", company="teleflow"),
    Person("hamza", "Hamza Iqbal", "recruiter", company="paybridge"),
    # Referrers: employees with a verified work email
    Person(
        "ahmed",
        "Ahmed Raza",
        "referrer",
        company="nexa",
        job_title="Senior Backend Engineer",
        team="Platform",
        teams=["backend", "platform"],
        limit=5,
        uni_domain="nust.edu.pk",
        university="National University of Sciences and Technology (NUST)",
        degree="BS Computer Science",
        grad_year=2019,
        skills=["Python", "Django", "PostgreSQL", "Docker", "AWS"],
    ),
    Person(
        "maryam",
        "Maryam Shah",
        "referrer",
        company="nexa",
        job_title="Full-Stack Engineer",
        team="Product",
        teams=["full_stack"],
        limit=3,
        uni_domain="nu.edu.pk",
        university="FAST National University of Computer and Emerging Sciences (FAST-NUCES)",
        degree="BS Software Engineering",
        grad_year=2020,
        skills=["React", "Node.js", "TypeScript", "PostgreSQL"],
    ),
    Person(
        "daniyal",
        "Daniyal Khan",
        "referrer",
        company="paybridge",
        job_title="Staff Backend Engineer",
        team="Payments",
        teams=["backend"],
        limit=5,
        uni_domain="nust.edu.pk",
        university="National University of Sciences and Technology (NUST)",
        degree="BS Computer Science",
        grad_year=2017,
        skills=["Python", "FastAPI", "PostgreSQL", "Redis", "AWS"],
    ),
    Person(
        "noor",
        "Noor Fatima",
        "referrer",
        company="paybridge",
        job_title="Data Engineer",
        team="Data",
        teams=["data"],
        limit=10,
        skills=["Python", "SQL", "Airflow", "Pandas"],
    ),
    Person(
        "faisal",
        "Faisal Mehmood",
        "referrer",
        company="cartwheel",
        job_title="Engineering Manager",
        team="Storefront",
        teams=["full_stack", "product"],
        limit=5,
        skills=["React", "TypeScript", "Node.js", "Leadership"],
    ),
    Person(
        "iqra",
        "Iqra Javed",
        "referrer",
        company="teleflow",
        job_title="Platform Engineer",
        team="Platform",
        teams=["platform", "backend"],
        limit=3,
        skills=["Kubernetes", "Linux", "Go", "Prometheus"],
    ),
    # Candidates
    Person(
        "ali",
        "Ali Hassan",
        "candidate",
        headline="Backend developer, Python and PostgreSQL",
        bio="Final-year student who has built and deployed three Django services.",
        city="Lahore",
        university="National University of Sciences and Technology (NUST)",
        uni_domain="nust.edu.pk",
        degree="BS Computer Science",
        grad_year=2026,
        skills=["Python", "Django", "PostgreSQL", "Docker", "REST API", "Git"],
        primary_role="backend",
        desired=["backend_engineer"],
        mode="hybrid",
        pay=(200_000, 350_000),
        summary=(
            "Backend developer finishing a BS in Computer Science at NUST, working mainly in Python, "
            "Django and PostgreSQL. Built a reporting endpoint during an internship at Nexa Labs and "
            "a campus marketplace used by 300 students. Looking for a junior backend role where "
            "clear APIs and tested code matter."
        ),
        experience=[
            (
                "Backend Intern",
                "Nexa Labs",
                "Lahore",
                "2025-08",
                [
                    "Built a reporting endpoint used by the support team",
                    "Cut a slow query from 4 seconds to 300 ms with an index",
                ],
            )
        ],
    ),
    Person(
        "sara",
        "Sara Noman",
        "candidate",
        headline="Frontend developer, React and TypeScript",
        bio="Builds accessible interfaces and cares about how a page feels.",
        city="Islamabad",
        university="FAST National University of Computer and Emerging Sciences (FAST-NUCES)",
        uni_domain="nu.edu.pk",
        degree="BS Software Engineering",
        grad_year=2025,
        skills=["React", "TypeScript", "JavaScript", "CSS", "Next.js", "Git"],
        primary_role="frontend",
        desired=["frontend_engineer", "full_stack_engineer"],
        mode="remote",
        pay=(180_000, 320_000),
        summary=(
            "Frontend developer who builds accessible interfaces with React and TypeScript. Rebuilt a "
            "checkout flow that raised conversion by 12% and moved a team's components into a shared "
            "design system. Looking for a product team that cares about how a page feels to use."
        ),
        experience=[
            (
                "Frontend Developer",
                "Pixel Studio",
                "Islamabad",
                None,
                [
                    "Rebuilt the checkout flow and raised conversion by 12%",
                    "Moved the team's components into a shared design system",
                ],
            )
        ],
    ),
    Person(
        "omar",
        "Omar Farooq",
        "candidate",
        headline="Fresh graduate looking for a first role",
        bio="Finished a degree last year and is looking for a place to learn.",
        city="Karachi",
        university="IBA Karachi",
        degree="BBA",
        grad_year=2025,
        skills=["Excel", "SQL"],
        desired=["data_engineer"],
        mode="on_site",
        pay=(60_000, 100_000),
    ),
    Person(
        "zoya",
        "Zoya Aslam",
        "candidate",
        headline="Just getting started on Patron",
        bio="",
        city="Lahore",
    ),
    Person(
        "hassan",
        "Hassan Raza",
        "candidate",
        headline="Full-stack engineer, five years in",
        bio="Has led small teams and owns features end to end.",
        city="Karachi",
        university="NED University",
        uni_domain="",
        degree="BE Software Engineering",
        grad_year=2020,
        skills=["Python", "FastAPI", "React", "PostgreSQL", "Redis", "AWS", "Docker"],
        primary_role="full_stack",
        desired=["full_stack_engineer", "backend_engineer"],
        mode="hybrid",
        pay=(500_000, 750_000),
        summary=(
            "Full-stack engineer with five years of product work, mostly in Python, FastAPI and React. "
            "Led a team of four on an order service handling 80,000 orders a day and cut deployment "
            "time from 40 to 8 minutes. Enjoys breaking large goals into small, safe steps."
        ),
        experience=[
            (
                "Senior Software Engineer",
                "Retail Cloud",
                "Karachi",
                None,
                [
                    "Led a team of four on the order service handling 80,000 orders a day",
                    "Cut deployment time from 40 to 8 minutes with a new pipeline",
                ],
            ),
            (
                "Software Engineer",
                "Bright Systems",
                "Karachi",
                "2022-12",
                ["Built the customer portal in React and FastAPI"],
            ),
        ],
    ),
    Person(
        "mehwish",
        "Mehwish Ali",
        "candidate",
        headline="Data and machine learning engineer",
        bio="Likes turning messy data into something people can use.",
        city="Lahore",
        university="Lahore University of Management Sciences (LUMS)",
        uni_domain="lums.edu.pk",
        degree="BS Computer Science",
        grad_year=2023,
        skills=["Python", "Pandas", "SQL", "Machine Learning", "scikit-learn", "Airflow"],
        primary_role="ai_ml",
        desired=["data_engineer"],
        mode="hybrid",
        pay=(300_000, 500_000),
        summary=(
            "Data engineer who builds pipelines in Python and SQL and the models that run on them. "
            "Automated a weekly report that saved ten hours and trained a churn model with 84% accuracy "
            "on 50,000 customers. Likes turning messy data into numbers a team can trust."
        ),
        experience=[
            (
                "Data Analyst",
                "Insight Works",
                "Lahore",
                None,
                [
                    "Automated a weekly report and saved 10 hours a week",
                    "Trained a churn model with 84% accuracy on 50,000 customers",
                ],
            )
        ],
    ),
    Person(
        "talha",
        "Talha Nasir",
        "candidate",
        headline="Computer science student, internship wanted",
        bio="Third-year student who builds small projects on weekends.",
        city="Islamabad",
        university="COMSATS University Islamabad",
        uni_domain="comsats.edu.pk",
        degree="BS Computer Science",
        grad_year=2027,
        skills=["Python", "JavaScript", "Git"],
        desired=["backend_engineer"],
        mode="on_site",
        pay=(30_000, 60_000),
    ),
    Person(
        "rabia",
        "Rabia Anwar",
        "candidate",
        headline="Platform and DevOps engineer",
        bio="Automates the boring parts of shipping software.",
        city="Islamabad",
        university="National University of Sciences and Technology (NUST)",
        uni_domain="nust.edu.pk",
        degree="BS Computer Science",
        grad_year=2022,
        skills=["Kubernetes", "Linux", "Docker", "Go", "Terraform", "AWS", "Prometheus"],
        primary_role="backend",
        desired=["platform_devops"],
        mode="hybrid",
        pay=(400_000, 650_000),
        summary=(
            "Platform engineer working with Kubernetes, Docker and AWS to make releases routine. Moved "
            "30 services to Kubernetes without downtime and cut the cloud bill by 22% through "
            "right-sizing. Automates the boring parts of shipping software."
        ),
        experience=[
            (
                "DevOps Engineer",
                "Cloud Nine",
                "Islamabad",
                None,
                [
                    "Moved 30 services to Kubernetes without downtime",
                    "Cut the cloud bill by 22% through right-sizing",
                ],
            )
        ],
    ),
]
BY_KEY = {person.key: person for person in PEOPLE}

# What makes a profile and a CV look complete. `starts` are the start months of
# the experience entries above, in the same order.
EXTRAS: dict[str, dict] = {
    "ali": {
        "starts": ["2025-06"],
        "projects": [
            (
                "Campus Marketplace",
                "Django, PostgreSQL, Docker",
                [
                    "Built listings, search and chat for 300 students at NUST",
                    "Wrote 120 tests and set up the deploy pipeline",
                ],
            ),
            (
                "Attendance API",
                "FastAPI, Redis",
                ["Served 2,000 check-ins a day with a 40 ms median response"],
            ),
        ],
        "certifications": [("AWS Certified Cloud Practitioner", "Amazon Web Services", "2025-11")],
    },
    "sara": {
        "starts": ["2025-07"],
        "employer": ("Pixel Studio", "pixelstudio-demo.com", "Frontend Developer"),
        "projects": [
            (
                "Design System",
                "React, TypeScript, Storybook",
                ["Built 40 accessible components used by 3 products"],
            )
        ],
        "certifications": [("Meta Front-End Developer", "Coursera", "2025-03")],
    },
    "omar": {
        "summary": (
            "Business graduate who is careful with data and works with Excel and SQL. Turned three "
            "years of shop sales into a weekly report the owner reads. Looking for a first data role "
            "with a team that teaches."
        ),
        "projects": [
            (
                "Sales Dashboard",
                "Excel, SQL",
                ["Turned 3 years of shop sales into a weekly report the owner reads"],
            )
        ],
        "certifications": [("SQL for Data Analysis", "Coursera", "2025-09")],
    },
    "hassan": {
        "starts": ["2023-01", "2020-07"],
        "employer": ("Retail Cloud", "retailcloud-demo.com", "Senior Software Engineer"),
        "certifications": [("AWS Solutions Architect Associate", "Amazon Web Services", "2024-05")],
    },
    "mehwish": {
        "starts": ["2023-08"],
        "employer": ("Insight Works", "insightworks-demo.com", "Data Analyst"),
        "projects": [
            (
                "Churn Model",
                "Python, scikit-learn",
                ["Predicted which of 50,000 customers would leave with 84% accuracy"],
            )
        ],
        "certifications": [("TensorFlow Developer", "Google", "2024-02")],
    },
    "talha": {
        "summary": (
            "Third-year computer science student who builds small tools with Python and JavaScript. "
            "Made an inventory tool that tracks 500 items for a campus store. Looking for an internship "
            "to learn how real teams ship."
        ),
        "projects": [
            (
                "Inventory Tool",
                "Python, JavaScript",
                [
                    "Built stock tracking for 500 items in a campus store",
                    "Added low-stock warnings the staff check daily",
                ],
            )
        ],
    },
    "rabia": {
        "starts": ["2022-08"],
        "employer": ("Cloud Nine", "cloudnine-demo.com", "DevOps Engineer"),
        "certifications": [("Certified Kubernetes Administrator", "CNCF", "2024-09")],
    },
}
# A new user who has not finished: no photo, links or verified sign-up email.
NEW_USER = "zoya"


def portrait(number: int, size: int = 240) -> bytes:
    """A drawn head-and-shoulders picture as a PNG: clearly not a real face."""
    back, front = [
        ((14, 124, 90), (214, 240, 230)),
        ((31, 92, 153), (219, 233, 247)),
        ((138, 75, 36), (248, 231, 214)),
        ((94, 66, 138), (233, 224, 246)),
        ((45, 92, 98), (216, 238, 240)),
        ((126, 46, 84), (247, 219, 232)),
    ][number % 6]
    half = size / 2
    rows = bytearray()
    for y in range(size):
        rows.append(0)  # PNG filter: none
        for x in range(size):
            head = (x - half) ** 2 + (y - size * 0.40) ** 2 <= (size * 0.20) ** 2
            body = ((x - half) / (size * 0.36)) ** 2 + ((y - size) / (size * 0.33)) ** 2 <= 1
            rows.extend(front if head or body else back)

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
        )

    header = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(bytes(rows), 9))
        + chunk(b"IEND", b"")
    )


# Who is connected to whom (the first asks, the second accepts).
CONNECTIONS = [
    ("ali", "ahmed"),
    ("ali", "maryam"),
    ("ali", "daniyal"),
    ("ali", "sara"),
    ("ali", "hassan"),
    ("sara", "maryam"),
    ("sara", "faisal"),
    ("omar", "ali"),
    ("hassan", "daniyal"),
    ("hassan", "noor"),
    ("hassan", "iqra"),
    ("mehwish", "noor"),
    ("mehwish", "ahmed"),
    ("talha", "faisal"),
    ("rabia", "iqra"),
    ("rabia", "ahmed"),
    ("omar", "iqra"),
    ("sara", "ahmed"),
    ("talha", "ali"),
    ("mehwish", "maryam"),
]
# Asks that stay unanswered, for the "requests" screen.
PENDING_CONNECTIONS = [("omar", "maryam"), ("zoya", "ali")]

SAVED = {
    "ali": ["nexa-backend", "pay-backend", "tele-backend"],
    "sara": ["cart-frontend", "nexa-fullstack"],
    "mehwish": ["pay-data", "cart-ml"],
    "hassan": ["pay-backend", "tele-platform"],
}

# Recommendations and Referrals. kind: "rec" or "ref". `how`: "ask" is the
# candidate asking, "offer" is the endorser writing unasked. `end` is where it
# stops: waiting, submitted, declined, withdrawn, and for submitted ones the
# company's answer (reviewed, shortlisted, rejected) or None.
GOOD = {
    "ali-nexa": "Ali built a reporting endpoint for our support team during his internship and "
    "owned it from the first idea to the release. He writes tests before he is asked and "
    "explains his choices clearly. I would be glad to work with him again.",
    "sara-cart": "Sara rebuilt a checkout flow I reviewed and made it faster and easier to use. "
    "She asks good questions about accessibility and follows through on the details that most "
    "people skip.",
    "hassan-pay": "Hassan led the order service rewrite I worked beside him on. He keeps a team "
    "calm during incidents, breaks big goals into small steps and leaves systems better than "
    "he found them.",
    "mehwish-pay": "Mehwish automated a reporting pipeline that saved her team hours every week. "
    "She explains her models in plain words and checks her numbers twice, which is exactly "
    "what a data team needs.",
    "omar-tele": "Omar is a quick learner who finished every task I gave him during our study "
    "group projects. He is reliable, polite and keeps asking what else he can pick up.",
    "ali-ref": "I worked next to Ali on a shared project and watched him debug a hard database "
    "problem patiently. He tells you what he does not know, which makes him easy to trust. "
    "Please consider him for an interview.",
    "mehwish-ref": "I know Mehwish through our data community and have read her pipeline code. "
    "It is clean and well tested. She would fit our data team well, so I am putting her forward.",
    "hassan-ref": "Hassan and I met at a backend meetup and later worked on a payments design "
    "review together. He thinks about failure before it happens. I am glad to refer him.",
    "talha-ref": "Talha built a small inventory tool for our store team on his own time and "
    "fixed every bug we reported within a day. He is early in his career but serious about "
    "learning, so I refer him for the internship.",
    "omar-ref": "Omar is eager and well organised. He is new to the field and would need "
    "guidance, but he learns fast and is pleasant to work with.",
}

# (kind, how, candidate, endorser, job, text key, ends)
STORIES = [
    ("rec", "ask", "ali", "ahmed", "nexa-backend", "ali-nexa", "shortlisted"),
    ("rec", "ask", "ali", "maryam", "nexa-fullstack", None, "waiting"),
    ("rec", "ask", "sara", "faisal", "cart-frontend", "sara-cart", "reviewed"),
    ("rec", "ask", "hassan", "daniyal", "pay-backend", None, "declined"),
    ("rec", "offer", "hassan", "daniyal", "tele-backend", "hassan-pay", "rejected"),
    ("rec", "ask", "mehwish", "noor", "pay-data", "mehwish-pay", "submitted"),
    ("rec", "ask", "omar", "ali", "tele-intern", "omar-tele", "submitted"),
    ("rec", "ask", "rabia", "iqra", "tele-platform", None, "withdrawn"),
    ("rec", "offer", "mehwish", "ahmed", "cart-ml", "mehwish-pay", "waiting"),
    ("rec", "ask", "talha", "faisal", "cart-growth", None, "waiting"),
    ("ref", "ask", "ali", "ahmed", "nexa-backend", "ali-ref", "shortlisted"),
    ("ref", "ask", "sara", "maryam", "nexa-fullstack", None, "waiting"),
    ("ref", "ask", "hassan", "daniyal", "pay-backend", "hassan-ref", "reviewed"),
    ("ref", "ask", "mehwish", "noor", "pay-data", "mehwish-ref", "shortlisted"),
    ("ref", "ask", "rabia", "iqra", "tele-platform", None, "declined"),
    ("ref", "offer", "talha", "faisal", "cart-growth", "talha-ref", "submitted"),
    ("ref", "ask", "ali", "daniyal", "pay-backend", None, "waiting"),
    ("ref", "ask", "omar", "iqra", "tele-intern", "omar-ref", "rejected"),
]
ANSWERS = {"reviewed", "shortlisted", "rejected"}


# --- driving the application ----------------------------------------------------


class SeedError(RuntimeError):
    pass


class Outbox:
    """Stands in for the email sender: keeps every email, so codes and invite
    links can be read back. Nothing leaves this process."""

    def __init__(self) -> None:
        self.sent: list[dict[str, str | None]] = []

    async def send(self, to: str, subject: str, body: str, html: str | None = None) -> None:
        self.sent.append({"to": to, "subject": subject, "body": body})

    def last_code(self) -> str:
        match = re.search(r"\b\d{6}\b", self.sent[-1]["body"] or "")
        if match is None:
            raise SeedError("the last email has no code")
        return match.group()

    def last_invite_token(self) -> str:
        match = re.search(r"register\?invite=(\S+)", self.sent[-1]["body"] or "")
        if match is None:
            raise SeedError("the last email has no invite link")
        return match.group(1)


def ok(response: Response, what: str) -> dict:
    """The JSON of a successful response, or a clear error naming the step."""
    if response.status_code >= 400:
        raise SeedError(f"{what}: {response.status_code} {response.text[:300]}")
    return response.json() if response.content else {}


class Demo:
    def __init__(self, client: AsyncClient, outbox: Outbox) -> None:
        self.http = client
        self.outbox = outbox
        self.tokens: dict[str, str] = {}
        self.ids: dict[str, str] = {}
        self.jobs: dict[str, str] = {}  # job key -> id
        self.companies_headers: dict[str, dict] = {}  # company key -> owner headers
        self.counts = {
            "companies": 0,
            "jobs": 0,
            "people": 0,
            "connections": 0,
            "recs": 0,
            "refs": 0,
        }

    def h(self, key: str) -> dict:
        return {"Authorization": f"Bearer {self.tokens[key]}"}

    async def post(self, who: str, url: str, what: str, **body) -> dict:
        return ok(await self.http.post(f"{API}{url}", headers=self.h(who), json=body), what)

    # --- people ---

    async def register(self, person: Person, email: str) -> None:
        person.email = email
        ok(
            await self.http.post(
                f"{API}/auth/register",
                json={
                    "email": email,
                    "password": DEMO_PASSWORD,
                    "full_name": person.name,
                    "role": person.role,
                },
            ),
            f"register {person.name}",
        )
        login = ok(
            await self.http.post(
                f"{API}/auth/login", json={"email": email, "password": DEMO_PASSWORD}
            ),
            f"log in {person.name}",
        )
        self.tokens[person.key] = login["access_token"]
        me = ok(await self.http.get(f"{API}/auth/me", headers=self.h(person.key)), "who am i")
        self.ids[person.key] = me["id"]
        self.counts["people"] += 1

    async def verify_email(self, who: str, email: str, kind: str) -> None:
        body = {"email": email, "kind": kind}
        ok(
            await self.http.post(f"{API}/verification/email/send", headers=self.h(who), json=body),
            f"send a code to {email}",
        )
        code = self.outbox.last_code()
        ok(
            await self.http.post(
                f"{API}/verification/email/confirm",
                headers=self.h(who),
                json={**body, "code": code},
            ),
            f"confirm {email}",
        )

    async def polish(self, person: Person) -> None:
        """A photo, a LinkedIn link, a phone number and a verified sign-up email."""
        if person.key == NEW_USER:
            return
        number = PEOPLE.index(person)
        ok(
            await self.http.put(
                f"{API}/profile/me/photo",
                headers=self.h(person.key),
                files={"file": ("photo.png", portrait(number), "image/png")},
            ),
            f"photo of {person.name}",
        )
        handle = person.name.lower().replace(" ", "-")
        await self.profile(
            person.key,
            {
                "linkedin_url": f"https://www.linkedin.com/in/patron-demo-{handle}",
                "phone": f"+92300{number:07d}",
            },
        )
        # Someone who joined from an invite link is verified already.
        me = ok(await self.http.get(f"{API}/auth/me", headers=self.h(person.key)), "who am i")
        if not me["is_email_verified"]:
            await self.verify_email(person.key, person.email, "account")

    async def profile(self, who: str, fields: dict) -> None:
        ok(
            await self.http.patch(f"{API}/profile/me", headers=self.h(who), json=fields),
            f"profile of {who}",
        )

    async def finish_onboarding(self, who: str, roles: list[str], company_role: str | None) -> None:
        """Walk the wizard to its last step (one step at a time, as the app
        requires), then press "Finish setup"."""
        for step in range(2, onboarding_step_count(roles, company_role) + 1):
            await self.profile(who, {"onboarding_step": step})
        ok(
            await self.http.post(f"{API}/profile/me/onboarding/complete", headers=self.h(who)),
            f"finish onboarding of {who}",
        )

    # --- companies and jobs ---

    async def company(self, company: Company) -> None:
        owner = BY_KEY[company.owner]
        await self.register(owner, _email(owner.name, company.domain))
        await self.verify_email(owner.key, owner.email, "employer")
        ok(
            await self.http.post(
                f"{API}/companies/me",
                headers=self.h(owner.key),
                json={
                    "name": company.name,
                    "website": f"https://www.{company.domain}",
                    "size": company.size,
                    "industry": company.industry,
                    "headquarters": f"{company.city}, Pakistan",
                },
            ),
            f"create {company.name}",
        )
        self.counts["companies"] += 1
        self.companies_headers[company.key] = self.h(owner.key)
        await self.profile(
            owner.key, {"city": company.city, "headline": f"Hiring at {company.name}"}
        )
        await self.profile(
            owner.key, {"bio": f"Leads hiring at {company.name} and reads every referral."}
        )
        await self.polish(owner)
        await self.finish_onboarding(owner.key, ["recruiter"], "owner")
        if company.interviewer:
            member = BY_KEY[company.interviewer]
            ok(
                await self.http.post(
                    f"{API}/companies/me/invites",
                    headers=self.h(owner.key),
                    json={"email": _email(member.name, company.domain), "role": "interviewer"},
                ),
                f"invite {member.name}",
            )
            token = self.outbox.last_invite_token()
            await self.register(member, _email(member.name, company.domain))
            await self.post(
                member.key, "/companies/invites/accept", f"{member.name} joins", token=token
            )
            await self.polish(member)
            await self.finish_onboarding(member.key, ["recruiter"], "interviewer")

    def description(self, job: Job, company: Company) -> tuple[str, str]:
        skills = ", ".join(job.skills[:4])
        description = (
            f"{company.name} is looking for a {job.title} based in {job.city}. "
            f"You will spend your time {job.about}. "
            f"You will work with {skills}, review work with teammates, and ship improvements "
            f"every week. We value clear writing, steady habits and people who ask good questions."
        )
        requirements = "\n".join(f"- Comfortable with {skill}" for skill in job.skills[:5])
        return description, requirements

    async def post_job(self, job: Job) -> None:
        company = next(c for c in COMPANIES if c.key == job.company)
        headers = self.companies_headers[job.company]
        description, requirements = self.description(job, company)
        body = {
            "title": job.title,
            "location": f"{job.city}, Pakistan",
            "work_mode": job.mode,
            "job_type": job.job_type,
            "level": job.level,
            "skills": job.skills,
            "description": description,
            "requirements": requirements,
            "referral_bonus": job.bonus,
            "openings": 1,
        }
        if job.pay:
            body["salary_min"], body["salary_max"] = job.pay
        created = ok(
            await self.http.post(f"{API}/companies/me/jobs", headers=headers, json=body),
            f"create job {job.title}",
        )
        self.jobs[job.key] = created["id"]
        if job.state in ("open", "closed"):
            ok(
                await self.http.post(
                    f"{API}/companies/me/jobs/{created['id']}/publish", headers=headers, json={}
                ),
                f"publish {job.title}",
            )
        if job.state == "closed":
            ok(
                await self.http.post(
                    f"{API}/companies/me/jobs/{created['id']}/close", headers=headers, json={}
                ),
                f"close {job.title}",
            )
        self.counts["jobs"] += 1

    # --- candidates and referrers ---

    async def referrer(self, person: Person) -> None:
        company = next(c for c in COMPANIES if c.key == person.company)
        await self.register(person, _email(person.name, company.domain))
        await self.verify_email(person.key, person.email, "employer")
        fields = {
            "employer_name": company.name,
            "job_title": person.job_title,
            "team": person.team,
            "referral_teams": person.teams,
            "monthly_referral_limit": person.limit,
            "headline": f"{person.job_title} at {company.name}",
            "skills": person.skills,
            "city": company.city,
            "bio": f"Works on the {person.team} team at {company.name} and enjoys helping good people get hired.",
        }
        if person.university:
            fields.update(
                university=person.university, degree=person.degree, graduation_year=person.grad_year
            )
        await self.profile(person.key, fields)
        if person.uni_domain:
            await self.verify_email(
                person.key,
                f"{person.name.lower().replace(' ', '.')}@{person.uni_domain}",
                "university",
            )
        await self.polish(person)
        await self.finish_onboarding(person.key, ["referrer"], None)

    async def candidate(self, person: Person) -> None:
        await self.register(person, _email(person.name, "patron-demo.com"))
        fields: dict = {"headline": person.headline, "city": person.city}
        if person.bio:
            fields["bio"] = person.bio
        if person.university:
            fields.update(
                university=person.university, degree=person.degree, graduation_year=person.grad_year
            )
        if person.skills:
            fields["skills"] = person.skills
        if person.primary_role:
            fields["primary_role"] = person.primary_role
        if person.desired:
            fields["desired_roles"] = person.desired
        if person.mode:
            fields["work_mode"] = person.mode
        if person.pay:
            fields["salary_min"], fields["salary_max"] = person.pay
        await self.profile(person.key, fields)
        if person.uni_domain:
            await self.verify_email(
                person.key,
                f"{person.name.lower().replace(' ', '.')}@{person.uni_domain}",
                "university",
            )
        extra = EXTRAS.get(person.key, {})
        if "employer" in extra:
            company, domain, title = extra["employer"]
            await self.profile(person.key, {"employer_name": company, "job_title": title})
            await self.verify_email(person.key, _email(person.name, domain), "employer")
        await self.polish(person)
        # Zoya is left half way on purpose: a new user who has not finished.
        if person.key != NEW_USER:
            await self.finish_onboarding(person.key, ["candidate"], None)
        if person.summary or extra.get("summary"):
            await self.cv(person)

    async def cv(self, person: Person) -> None:
        created = ok(
            await self.http.post(
                f"{API}/cvs", headers=self.h(person.key), json={"name": "Main CV", "prefill": True}
            ),
            f"CV of {person.name}",
        )
        data = created["data"]
        extra = EXTRAS.get(person.key, {})
        handle = person.name.lower().replace(" ", "")
        number = PEOPLE.index(person)
        data["basics"]["phone"] = f"+92300{number:07d}"
        data["basics"]["links"] = [
            f"linkedin.com/in/patron-demo-{handle}",
            f"github.com/patron-demo-{handle}",
        ]
        data["summary"] = person.summary or extra["summary"]
        starts = extra.get("starts", [])
        data["experience"] = [
            {
                "title": title,
                "organisation": organisation,
                "location": place,
                "start": starts[index] if index < len(starts) else None,
                "end": end,
                "current": end is None,
                "bullets": bullets,
            }
            for index, (title, organisation, place, end, bullets) in enumerate(person.experience)
        ]
        data["projects"] = [
            {"title": title, "organisation": tools, "bullets": bullets}
            for title, tools, bullets in extra.get("projects", [])
        ]
        data["certifications"] = [
            {"title": title, "organisation": issuer, "end": month}
            for title, issuer, month in extra.get("certifications", [])
        ]
        data["languages"] = [
            {"name": "English", "level": "Fluent"},
            {"name": "Urdu", "level": "Native"},
        ]
        ok(
            await self.http.put(
                f"{API}/cvs/{created['id']}",
                headers=self.h(person.key),
                json={"version": created["version"], "data": data},
            ),
            f"save CV of {person.name}",
        )
        # The same CV as the profile's uploaded file, which endorsers can open.
        pdf = await self.http.get(f"{API}/cvs/{created['id']}/pdf", headers=self.h(person.key))
        if pdf.status_code >= 400:
            raise SeedError(f"PDF of {person.name}'s CV: {pdf.status_code} {pdf.text[:300]}")
        file_name = f"{person.name.replace(' ', '_')}_CV.pdf"
        ok(
            await self.http.put(
                f"{API}/profile/me/cv",
                headers=self.h(person.key),
                files={"file": (file_name, pdf.content, "application/pdf")},
            ),
            f"upload CV of {person.name}",
        )

    # --- connections, saved jobs, stories ---

    async def connect(self, one: str, other: str, *, accept: bool) -> None:
        await self.post(
            one, "/connections/requests", f"{one} asks {other}", user_id=self.ids[other]
        )
        if not accept:
            return
        # The newest request to `other` is the one just sent.
        received = ok(
            await self.http.get(f"{API}/connections/requests", headers=self.h(other)),
            f"{other}'s requests",
        )
        ok(
            await self.http.post(
                f"{API}/connections/requests/{received[0]['id']}/accept", headers=self.h(other)
            ),
            f"{other} accepts {one}",
        )
        self.counts["connections"] += 1

    async def story(
        self, kind: str, how: str, cand: str, endo: str, job: str, text: str | None, end: str
    ) -> None:
        base = f"{API}/{'recommendations' if kind == 'rec' else 'referrals'}"
        job_id = self.jobs[job]
        written = GOOD.get(text or "", "")
        if how == "ask":
            item = ok(
                await self.http.post(
                    f"{base}/requests",
                    headers=self.h(cand),
                    json={"job_id": job_id, "endorser_id": self.ids[endo]},
                ),
                f"{cand} asks {endo}",
            )
            if end == "waiting":
                return self.tally(kind)
            if end == "declined":
                await self.post(
                    endo,
                    f"{base.removeprefix(API)}/{item['id']}/decline",
                    "decline",
                    reason="I have not worked with them closely enough to say much.",
                )
                return self.tally(kind)
            if end == "withdrawn":
                await self.post(cand, f"{base.removeprefix(API)}/{item['id']}/withdraw", "withdraw")
                return self.tally(kind)
            await self.post(
                endo,
                f"{base.removeprefix(API)}/{item['id']}/submit",
                "submit",
                recommendation=written,
            )
        else:
            item = ok(
                await self.http.post(
                    base,
                    headers=self.h(endo),
                    json={
                        "job_id": job_id,
                        "candidate_id": self.ids[cand],
                        "recommendation": written,
                    },
                ),
                f"{endo} writes for {cand}",
            )
            if end == "waiting":
                return self.tally(kind)
            await self.post(cand, f"{base.removeprefix(API)}/{item['id']}/accept", "accept")
        if end in ANSWERS:
            company = next(j for j in JOBS if j.key == job).company
            ok(
                await self.http.put(
                    f"{API}/companies/me/jobs/{job_id}/recommendations/{item['id']}/response",
                    headers=self.companies_headers[company],
                    json={"status": end},
                ),
                f"the company answers ({end})",
            )
        self.tally(kind)

    def tally(self, kind: str) -> None:
        self.counts["recs" if kind == "rec" else "refs"] += 1


# --- running it -----------------------------------------------------------------


async def refuse_unless_safe(reset: bool) -> None:
    settings = get_settings()
    if settings.app_env == "production":
        raise SystemExit("Refusing: APP_ENV=production.")
    database = make_url(settings.database_url).database
    async with SessionLocal() as session:
        users = (await session.execute(text("SELECT count(*) FROM users"))).scalar_one()
    if not reset:
        raise SystemExit(
            f"Refusing without --reset. Database {database!r} has {users} users; --reset EMPTIES "
            "the users and companies tables (and everything that belongs to them) first."
        )
    print(f"Emptying database {database!r} ({users} users) ...")
    async with engine.begin() as connection:
        await connection.execute(text("TRUNCATE TABLE users, companies RESTART IDENTITY CASCADE"))


async def seed() -> Demo:
    outbox = Outbox()
    # Put back whatever was there (a test may have its own), rather than just removing.
    before = dict(app.dependency_overrides)
    app.dependency_overrides[get_email_sender] = lambda: outbox
    app.dependency_overrides[get_rate_limiter] = lambda: RateLimiter(None)
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://demo") as client:
            demo = Demo(client, outbox)
            for company in COMPANIES:
                await demo.company(company)
            for job in JOBS:
                await demo.post_job(job)
            for person in PEOPLE:
                if person.role == "referrer":
                    await demo.referrer(person)
            for person in PEOPLE:
                if person.role == "candidate":
                    await demo.candidate(person)
            for one, other in CONNECTIONS:
                await demo.connect(one, other, accept=True)
            for one, other in PENDING_CONNECTIONS:
                await demo.connect(one, other, accept=False)
            for who, keys in SAVED.items():
                for key in keys:
                    ok(
                        await client.put(f"{API}/jobs/{demo.jobs[key]}/save", headers=demo.h(who)),
                        "save a job",
                    )
            for story in STORIES:
                await demo.story(*story)
            return demo
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(before)


def report(demo: Demo) -> None:
    c = demo.counts
    print(
        f"\nDone: {c['people']} people, {c['companies']} companies, {c['jobs']} jobs, "
        f"{c['connections']} connections, {c['recs']} recommendations, {c['refs']} referrals."
    )
    # Not printed: it is written in docs/DEMO.md, and logging a password is a bad habit.
    print("\nEvery account has the same password, written in docs/DEMO.md.\n")
    print(f"{'Role':<12}{'Name':<18}{'Email'}")
    for person in PEOPLE:
        role = person.role
        if role == "recruiter":
            owner = any(c.owner == person.key for c in COMPANIES)
            role = "owner" if owner else "interviewer"
        print(f"{role:<12}{person.name:<18}{person.email}")


async def main(reset: bool) -> None:
    logging.disable(logging.CRITICAL)  # one log line per request would drown the output
    try:
        await refuse_unless_safe(reset)
        demo = await seed()
        report(demo)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fill a local database with demo data.")
    parser.add_argument(
        "--reset", action="store_true", help="empty users and companies first (required)"
    )
    asyncio.run(main(parser.parse_args().reset))
