import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it } from 'vitest'

import PrivacyPage from './PrivacyPage'
import TermsPage from './TermsPage'

function renderAt(path) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/terms" element={<TermsPage />} />
        <Route path="/privacy" element={<PrivacyPage />} />
        <Route path="/" element={<p>Home</p>} />
      </Routes>
    </MemoryRouter>,
  )
}

describe('TermsPage', () => {
  it('renders the terms, including the referral-bonus statement', () => {
    renderAt('/terms')

    expect(screen.getByRole('heading', { name: 'Terms of Service' })).toBeInTheDocument()
    expect(screen.getByText(/Patron does not pay this bonus\./)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Privacy Policy' })).toHaveAttribute(
      'href',
      '/privacy',
    )
  })

  it('has a link back home', () => {
    renderAt('/terms')

    expect(screen.getByRole('link', { name: 'Back' })).toHaveAttribute('href', '/')
  })
})

describe('PrivacyPage', () => {
  it('renders the privacy policy, including what AI never sends', () => {
    renderAt('/privacy')

    expect(screen.getByRole('heading', { name: 'Privacy Policy' })).toBeInTheDocument()
    expect(
      screen.getByText(/never your name, email address, or phone number/),
    ).toBeInTheDocument()
  })
})
