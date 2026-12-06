import { createContext, useContext } from 'react'

/**
 * What the editor's form gives the parts inside it that act on the CV (the AI
 * buttons), without passing it through every level.
 *
 * - `cvId`: the CV being edited
 * - `applyValue(path, value)`: set a field the way typing would, so the preview,
 *   the undo history and the auto-save all see it
 * - `ensureSaved()`: save what is on screen first; resolves true when the saved
 *   CV is up to date. The AI reads the saved CV, not the screen.
 *
 * @typedef {object} CvEditor
 * @property {string} cvId
 * @property {(path: (string|number)[], value: unknown) => void} applyValue
 * @property {() => Promise<boolean>} ensureSaved
 */
export const CvEditorContext = createContext(/** @type {CvEditor | null} */ (null))

/** The editor around this component. Only valid inside the CV form. */
export function useCvEditor() {
  const editor = useContext(CvEditorContext)
  if (!editor) throw new Error('useCvEditor must be used inside the CV editor')
  return editor
}
