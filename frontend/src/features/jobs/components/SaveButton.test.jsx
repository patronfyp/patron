import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { App as AntApp } from 'antd'
import { describe, expect, it } from 'vitest'

import outline from '@/assets/icons/bookmark-18.svg'
import filled from '@/assets/icons/bookmark-filled-18.svg'

import SaveButton from './SaveButton'

function renderButton(saved) {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <AntApp>
        <SaveButton job={{ id: 'j-1', title: 'Backend Engineer', saved }} />
      </AntApp>
    </QueryClientProvider>,
  )
  return screen.getByRole('button')
}

const iconOf = (button) => button.querySelector('span').style.getPropertyValue('--icon')

describe('SaveButton', () => {
  it('draws a filled bookmark once the job is saved', () => {
    const button = renderButton(true)

    expect(button).toHaveAttribute('aria-pressed', 'true')
    expect(iconOf(button)).toBe(`url("${filled}")`)
  })

  it('draws the outline while it is not saved', () => {
    const button = renderButton(false)

    expect(button).toHaveAttribute('aria-pressed', 'false')
    expect(iconOf(button)).toBe(`url("${outline}")`)
    expect(filled).not.toBe(outline)
  })
})
