import LegalLayout from '../components/LegalLayout'

/**
 * `/privacy` (#223): what Patron collects, who sees it, and how to delete or
 * export it. The same text lives in `docs/legal/privacy.md`.
 */
function PrivacyPage() {
  return (
    <LegalLayout title="Privacy Policy" updated="10 December 2026">
      <p>
        Patron (“we”, “us”) runs a hiring platform where a candidate reaches a company’s pipeline
        only through a Recommendation, an Employee Referral, or an Alumni Referral - never an
        “Apply” button. This page explains what we collect about you, who sees it, and how you can
        delete or export it.
      </p>

      <h2>What we collect</h2>
      <ul>
        <li>
          <strong>Account details</strong>: your name, email, password (stored hashed, never in
          plain text), and the roles you sign up for (candidate, referrer, recruiter).
        </li>
        <li>
          <strong>Profile</strong>: headline, city, phone, bio, LinkedIn URL, university, degree,
          graduation year, employer, job title, skills, salary and location preferences, and a
          profile photo, if you add them.
        </li>
        <li>
          <strong>Your CV</strong>: either the file you upload (PDF or DOCX), or the CV you build in
          CV Builder - its sections, versions, and which template you picked.
        </li>
        <li>
          <strong>Verification</strong>: the work or university email you verify, and any document
          you upload to prove your employer or university (an offer letter, a student card, for
          instance) when an email alone isn’t enough.
        </li>
        <li>
          <strong>Endorsements</strong>: every Recommendation and Referral you send, receive, or
          answer - its note, its text, its status, and, for a Referral, its reference code and
          whether it’s eligible for your company’s bonus.
        </li>
        <li>
          <strong>Usage</strong>: sign-in times, and the connections, jobs and companies you
          interact with, so the product can work at all.
        </li>
      </ul>
      <p>
        We do not collect more than a role needs: a candidate’s recruiter never sees their phone
        number; a candidate never sees who else applied.
      </p>

      <h2>Who sees what</h2>
      <ul>
        <li>
          Your public profile (name, headline, photo, university, skills, and your Verified Employee
          / Verified Alumnus marks) is visible to any signed-in user, the same way a LinkedIn
          profile is.
        </li>
        <li>
          Your phone, CV, salary preferences, and onboarding progress are private to you, except
          where a module has already decided someone else may read them - today, only an endorser
          you’ve asked to recommend you can read your CV, and only while deciding.
        </li>
        <li>
          A company’s recruiters and owners see the Recommendations and Referrals submitted for
          their own jobs - never for anyone else’s. Interviewers can read the same list but cannot
          act on it.
        </li>
        <li>
          Verification documents are seen only by the person reviewing them; they are never shown to
          anyone else, including the company you’re verifying for.
        </li>
      </ul>
      <p>
        We do not sell your data, and we do not share it with anyone outside Patron except where
        this page says so, or where the law requires it.
      </p>

      <h2>AI features</h2>
      <p>
        Patron uses an AI model for some features - drafting a job description, explaining a match,
        drafting a recommendation, and reviewing an uploaded CV. For every one of these, we send the
        model only what the feature needs (a headline, skills, a job’s text, your CV’s text) and{' '}
        <strong>never your name, email address, or phone number</strong> - a CV’s text has these
        redacted before anything is sent. The model’s reply is always shown to you or the relevant
        person before it is saved anywhere; nothing an AI drafts is submitted on its own.
      </p>

      <h2>How long we keep it</h2>
      <ul>
        <li>Your account and profile data is kept for as long as your account exists.</li>
        <li>
          A declined, withdrawn or expired Recommendation or Referral stays in both people’s
          accounts, so both sides can still see what happened, until one of them deletes their
          account (see below).
        </li>
        <li>
          Answers the AI has already given are cached and kept so the same question is never
          re-asked - they hold no personal data (see “AI features” above).
        </li>
        <li>
          If you delete your account, everything the account holds is deleted: your profile, CVs,
          photo, documents, connections, saved jobs, notifications and sign-in sessions. The
          Recommendations and Referrals you wrote or received are deleted too, so the other person
          no longer sees them. If you own a company, the longest-standing recruiter becomes its
          owner; if there is none, the company and its jobs are deleted. One limit: a notification
          that someone else already received may still contain your name in its text.
        </li>
      </ul>

      <h2>Deleting or exporting your data</h2>
      <p>
        In <strong>Settings</strong> you can download a copy of your data (a JSON file with your
        account, profile, CVs, connections, recommendations and referrals, verification records,
        saved jobs and notifications) and delete your account. Deleting asks for your password again
        (or your email, if you sign in with LinkedIn only) and cannot be undone. If you cannot sign
        in, email us at <strong>privacy@patron.app</strong> from your account’s address and we will
        do either by hand.
      </p>

      <h2>Contact</h2>
      <p>Questions about this policy, or about your data: privacy@patron.app.</p>

      <h2>Changes to this policy</h2>
      <p>
        If this policy changes in a way that matters, we’ll say so on this page and update the date
        at the top.
      </p>
    </LegalLayout>
  )
}

export default PrivacyPage
