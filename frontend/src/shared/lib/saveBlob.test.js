import { afterEach, describe, expect, it, vi } from 'vitest'

import { filenameFrom, saveBlob } from './saveBlob'

afterEach(() => vi.restoreAllMocks())

describe('filenameFrom', () => {
  it('reads an encoded name', () => {
    expect(filenameFrom("attachment; filename*=UTF-8''Ali%20Khan.pdf", 'cv')).toBe('Ali Khan.pdf')
  })

  it('reads a quoted name', () => {
    expect(filenameFrom('attachment; filename="Backend-CV.pdf"', 'cv')).toBe('Backend-CV.pdf')
  })

  it('falls back when there is none', () => {
    expect(filenameFrom(undefined, 'cv.pdf')).toBe('cv.pdf')
    expect(filenameFrom('inline', 'cv.pdf')).toBe('cv.pdf')
  })
})

describe('saveBlob', () => {
  it('clicks a link to the file under its name, and lets go of the URL afterwards', async () => {
    URL.createObjectURL = vi.fn(() => 'blob:file')
    URL.revokeObjectURL = vi.fn()
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function () {
      expect(this.download).toBe('cv.pdf')
      expect(this.href).toBe('blob:file')
    })

    saveBlob(new Blob(['x']), 'cv.pdf')

    expect(click).toHaveBeenCalledOnce()
    // Not before the browser has started the download.
    expect(URL.revokeObjectURL).not.toHaveBeenCalled()
    await new Promise((resolve) => setTimeout(resolve, 0))
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:file')
  })
})
