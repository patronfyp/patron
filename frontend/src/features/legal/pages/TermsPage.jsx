import { Link } from 'react-router-dom'

import LegalLayout from '../components/LegalLayout'

/**
 * `/terms` (#223): acceptable use, honest endorsements, and that Patron
 * doesn’t pay referral bonuses. The same text lives in `docs/legal/terms.md`.
 */
function TermsPage() {
  return (
    <LegalLayout title="Terms of Service" updated="10 December 2026">
      <p>
        These terms cover your use of Patron. By creating an account, you agree to
        them and to our <Link to="/privacy">Privacy Policy</Link>.
      </p>

      <h2>What Patron is</h2>
      <p>
        Patron is a hiring platform with no “Apply” button. A candidate reaches a
        company’s pipeline only through a Recommendation from a connection, a
        Referral from a verified employee of that company, or a Referral from a
        verified alumnus of their university. Vouching for someone is a visible,
        accountable act, not an anonymous one.
      </p>

      <h2>Acceptable use</h2>
      <ul>
        <li>
          Use your own real name and a work or university email you can actually
          verify. Verifying someone else’s employment or education is not allowed.
        </li>
        <li>
          <strong>Every endorsement must be honest.</strong> A Recommendation or a
          Referral is a real statement that you know and vouch for the candidate;
          writing one for someone you don’t know, or exaggerating what you know, is a
          breach of these terms and may get your account suspended.
        </li>
        <li>
          Don’t scrape, re-sell, or use Patron’s data (profiles, endorsements, job
          listings) for anything other than your own hiring or job search on the
          platform.
        </li>
        <li>
          Don’t upload anything you don’t have the right to upload - a CV, an offer
          letter, a document - that isn’t yours or doesn’t belong to you.
        </li>
        <li>
          Don’t try to break the platform’s trust model: no fake connections, no
          asking someone to vouch for you to get past a referral requirement without
          actually knowing them, no submitting the same request to get around a
          limit.
        </li>
      </ul>

      <h2>Referral bonuses</h2>
      <p>
        Some jobs mark themselves as eligible for a referral bonus.{' '}
        <strong>Patron does not pay this bonus.</strong> It is the hiring company’s
        own policy and the company’s own money; Patron only shows whether a given job
        and referral are eligible, based on what the company told us when they posted
        the job. Any dispute about a bonus payment is between you and the company.
      </p>

      <h2>Your content</h2>
      <p>
        You keep ownership of what you write and upload - your profile, your CV, your
        recommendations and referrals. By submitting it, you give Patron the licence
        to store it and show it to the people this platform is designed to show it to
        (see the Privacy Policy for exactly who that is). We don’t claim any broader
        rights to it.
      </p>

      <h2>AI features</h2>
      <p>
        Some features use an AI model to draft or explain things - a job description,
        a match explanation, a recommendation, feedback on a CV. The AI is advisory
        only: it fills in a box that a person reads, edits and decides on. Patron does
        not let an AI submit, approve or decide anything on its own.
      </p>

      <h2>Accounts and suspension</h2>
      <p>
        You’re responsible for keeping your password and your account secure. We may
        suspend or close an account that breaks these terms - most commonly, a
        dishonest endorsement, impersonation, or trying to defeat the verification or
        referral rules.
      </p>

      <h2>No warranty, limits on liability</h2>
      <p>
        Patron is provided “as is”. We work to keep match scores, AI drafts and
        referral eligibility accurate, but none of them are a guarantee of a job, a
        referral bonus, or a hiring decision - those are made by the companies and
        people using the platform, not by Patron.
      </p>

      <h2>Changes to these terms</h2>
      <p>
        If these terms change in a way that matters, we’ll say so on this page and
        update the date at the top. Continuing to use Patron after a change means you
        accept it.
      </p>

      <h2>Contact</h2>
      <p>Questions about these terms: privacy@patron.app.</p>
    </LegalLayout>
  )
}

export default TermsPage
