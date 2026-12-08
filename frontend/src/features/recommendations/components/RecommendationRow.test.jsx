import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'

import { REFERRAL } from '../lib/kinds'

import RecommendationRow from './RecommendationRow'

const person = (id, name) => ({
  user_id: id,
  full_name: name,
  photo_url: null,
  avatar_url: null,
  headline: null,
  job_title: null,
  employer_name: null,
  university: null,
})

const row = (extra = {}) => ({
  id: 'ref-1',
  status: 'submitted',
  my_side: 'candidate',
  job: { title: 'Backend Engineer', company: { name: 'Garner' } },
  candidate: person('u-ali', 'Ali Khan'),
  endorser: person('u-sara', 'Sara Ahmed'),
  reference_code: 'REF-7K3QF2',
  company_status: null,
  ...extra,
})

function renderRow(recommendation) {
  render(
    <MemoryRouter>
      <RecommendationRow recommendation={recommendation} kind={REFERRAL} />
    </MemoryRouter>,
  )
}

describe('RecommendationRow', () => {
  it('shows the company’s answer once there is one', () => {
    renderRow(row({ company_status: 'shortlisted' }))

    expect(screen.getByText('Garner shortlisted this.')).toBeInTheDocument()
  })

  it('says nothing about the company before it answers', () => {
    renderRow(row())

    expect(screen.queryByText(/Garner (has|shortlisted|didn’t)/)).not.toBeInTheDocument()
  })
})
