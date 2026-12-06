/**
 * Hands a downloaded file to the browser to save, under `filename`.
 *
 * @param {Blob} blob
 * @param {string} filename
 */
export function saveBlob(blob, filename) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  // Some browsers start the download on the next tick, after `click()`
  // returns - revoking right away can cancel it.
  setTimeout(() => URL.revokeObjectURL(url), 0)
}

/**
 * The file name in a Content-Disposition header: `filename*=UTF-8''...` or
 * `filename="..."`. `fallback` when there is none.
 *
 * @param {string | undefined} disposition
 * @param {string} fallback
 */
export function filenameFrom(disposition, fallback) {
  const encoded = disposition?.match(/filename\*=UTF-8''([^;]+)/)?.[1]
  if (encoded) return decodeURIComponent(encoded)
  return disposition?.match(/filename="([^"]+)"/)?.[1] ?? fallback
}
