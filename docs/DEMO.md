# Demo: the mid-year evaluation, in 15 minutes

What to show, in what order, with which account, and what to say. The data comes from `backend/scripts/seed_demo.py`, so every name below exists after one command.

## Before you start (10 minutes, the day before and again an hour before)

1. **Start the services.** Postgres and Redis running (Redis: `docker start patron-redis`; without it sign-in answers 503, because the limits that guard passwords refuse when Redis is down). Backend: `uv run uvicorn app.main:app`. Frontend: `npm run dev`.
2. **Put the demo data in** (this EMPTIES the users and companies tables first):
   ```
   cd backend
   uv run alembic upgrade head
   uv run python scripts/seed_demo.py --reset
   ```
   It prints the accounts. **Every password is `Demo12345!`.** Run it again any time to start from the same state.
3. **AI:** `GROQ_API_KEY` is set in `backend/.env`. Press "Draft with AI" once before you start, so the first call is not the one in front of the examiners.
4. **Use one browser, with a private window for each extra person**, so signing in as someone else does not sign you out. Keep these open and signed in before you start: Ali (candidate), Daniyal (referrer), Bilal (recruiter).
5. Browser zoom 100%, full-screen, notifications off.

## The people

| Name | Role | Email | What the data gives them |
|---|---|---|---|
| **Ali Hassan** | Candidate | ali.hassan@patron-demo.com | A complete profile (photo, verified emails, uploaded CV with projects), 7 connections, a shortlisted recommendation and referral at Nexa Labs, and two requests still waiting |
| **Daniyal Khan** | Referrer at Paybridge | daniyal.khan@paybridge-demo.com | Ali's referral request is waiting for him |
| **Ahmed Raza** | Referrer at Nexa Labs | ahmed.raza@nexalabs-demo.com | Same university as Ali (verified), the best fit for Ali's Nexa job |
| **Bilal Ahmed** | Recruiter, owns Paybridge | bilal.ahmed@paybridge-demo.com | 6 jobs, an inbox with answered and unanswered items |
| **Sana Malik** | Recruiter, owns Nexa Labs | sana.malik@nexalabs-demo.com | Shortlisted Ali's recommendation and referral |
| **Mehwish Ali** | Candidate | mehwish.ali@patron-demo.com | Someone (Ahmed) recommended her unasked: she must agree |
| **Zoya Aslam** | Candidate, half-finished | zoya.aslam@patron-demo.com | New user, no connections: the empty state |

Full list of accounts: printed by the script. Companies are made up (`*-demo.com`), no email is ever sent.

## The talk, minute by minute

**0:00 - 1:30. What Patron is.** Hiring is full of strangers. Patron lets a candidate reach a company only through someone who vouches for them, in three ways: a **Recommendation** from a connection, an **Employee Referral** from someone who works at the company, and (later) an **Alumni Referral**. Everyone's claims are checked: a work email proves where someone works. There is no "Apply" button.

**1:30 - 4:00. The candidate (Ali).**
- Home: "Recommended for you". Open **Jobs**, then the **For you** tab: Backend Engineer (Python) at Nexa Labs is first with a 100% match (the Paybridge job you use next is 43%, so the ranking visibly differs). Say: the score is plain arithmetic on skills, level, place and pay; the AI only explains it afterwards.
- Open the job. Show the match, the skills, and **Save**.
- Quickly open **CVs**: Ali's CV, the live preview, **Download PDF**, and **Tailor my CV** for this job. Then **Profile**: verified university mark.

**4:00 - 7:30. Flow 1: a Recommendation.**
- As Ali, open **Senior Backend Engineer** (Paybridge, from the Jobs board). Click **Ask for a recommendation**. The list of connections puts **Daniyal** first (score 75) with a **Best fit** tag and the reasons ("Lists 5 of the job's skills", "Works as Staff Backend Engineer", "Verified at the same university as you"). Add a short note and send.
- Switch to **Daniyal** (private window). The bell shows a notification; open **Recommendations**, open Ali's request, press **Draft with AI**: a draft appears that uses Ali's profile and note and never his name or contact details. Edit a line, **Submit**.
- Back as Ali: a notification "Daniyal recommended you".
- *The other direction:* sign in as **Mehwish**. Ahmed recommended her unasked and she must press **Agree to be put forward** before it counts.

**7:30 - 10:30. Flow 2: an Employee Referral.**
- As Daniyal, open **Referrals**: Ali's request for the Paybridge job is waiting. Open it, **Draft with AI** (a referral is a note to the hiring team, so the draft sounds different from a recommendation), edit, **Submit**. A code like `REF-XXXXXX` appears: the three people and the company quote it.
- As Ali, open the same job: **Who can refer you** shows Daniyal; the referral and its code are on **Referrals**.

**10:30 - 13:00. Flow 3: the company's inbox (Bilal).**
- Sign in as **Bilal**: **Company jobs**, open Senior Backend Engineer. The inbox lists recommendations and referrals with badges and who vouched. Hassan's earlier referral is "Reviewed"; Ali's two are new.
- **Shortlist** Ali's referral. As Ali (or in his window) a notification arrives with the answer, and he can no longer withdraw. Show **Reject** on another item to show it is a real decision.
- Show an interviewer (Hamza Iqbal at Paybridge): can read, cannot answer.

**13:00 - 14:30. Everything else, in one breath.**
- **Post a job in four steps** (as Bilal): the role, the posting (**Write with AI**), skills and pay, review with the live preview and the publish checklist. Try a duplicate: it is refused with a link to the existing job.
- **Trust and safety:** limits on every write, sessions in a secure cookie with "Log out everywhere", download and delete your own data (Settings), Terms and Privacy pages. Point to `docs/SECURITY.md`.
- **Empty states:** sign in as Zoya for a new user's view.

**14:30 - 15:00. What is next.** Alumni Referrals, deployment, end-to-end tests.

## If something goes wrong

| What happens | What to do |
|---|---|
| "Draft with AI" says AI is unavailable | Say so (that is the designed behaviour: the app never needs AI to work), type your own text. Ready-made text for a recommendation: *"Ali built a reporting endpoint for our support team and owned it from the first idea to the release. He writes tests before he is asked and explains his choices clearly. I would be glad to work with him again."* |
| Sign-in answers 503 or "too many attempts" | Redis is not running (`docker start patron-redis`), or you signed in too many times: wait, or restart the backend. |
| A page is empty or someone is missing | Run `uv run python scripts/seed_demo.py --reset` again and reload. |
| You made a mess | Same command: it gives you the same demo every time. |

## Dry run (both people, once)

- [ ] Run the setup above on the machine you will use.
- [ ] Walk the talk with a timer. It should end at 15:00 or earlier.
- [ ] Each of you plays both parts once (presenter and the one who answers the questions).
- [ ] Write down every step that did not work and tell Rafay.
