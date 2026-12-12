import { describe, expect, it } from 'vitest'

import { profileStrength } from './profileStrength'

const FULL = {
  photo_url: '/photo.png',
  headline: 'Engineer',
  bio: 'I build things.',
  linkedin_url: 'https://linkedin.com/in/me',
  cv: { filename: 'cv.pdf' },
  skills: ['Python'],
  desired_roles: ['backend_engineer'],
}
const VERIFIED = { email_verified: true, university_email: { email: 'me@lums.edu.pk' } }

describe('profileStrength', () => {
  it('is complete with nothing left to do', () => {
    expect(profileStrength(FULL, VERIFIED)).toMatchObject({
      percent: 100,
      nextStep: null,
      nextPath: null,
      remaining: 0,
    })
  })

  it('sends an unverified email to the verification section', () => {
    const strength = profileStrength(FULL, { ...VERIFIED, email_verified: false })

    expect(strength).toMatchObject({ nextStep: 'Verify your email', remaining: 1 })
    expect(strength.nextPath).toBe('/profile/edit#emails')
  })

  it('sends a missing CV, photo or field to Edit profile, where it can now be done', () => {
    expect(profileStrength({ ...FULL, cv: null }, VERIFIED).nextPath).toBe('/profile/edit')
    expect(profileStrength({ ...FULL, photo_url: null }, VERIFIED).nextPath).toBe('/profile/edit')
  })
})
