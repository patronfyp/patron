import { useState } from 'react'

import { App, Button, Tooltip } from 'antd'

import sparkleIcon from '@/assets/icons/sparkle-16.svg'
import { useAiStatus } from '@/features/ai'
import Icon from '@/shared/components/Icon/Icon'

import { useImproveText } from '../hooks/useCvAi'
import { aiErrorMessage } from '../lib/aiMessages'
import { useCvEditor } from '../lib/cvEditorContext'

import styles from './ImproveWithAi.module.css'

/** The shortest passage the AI is asked about (the backend refuses less). */
export const MIN_IMPROVE_LENGTH = 10

/**
 * "Improve with AI" for one passage - the summary, or one bullet. Nothing is
 * changed until the user takes the suggestion. Returns the two parts to place:
 * the button, and the suggestion (null until there is one).
 *
 * @param {object} props
 * @param {'summary' | 'bullet'} props.part
 * @param {string | undefined} props.text - what is in the field now
 * @param {(string|number)[]} props.path - where the field is in the form
 * @param {string} props.label - names the button, e.g. "summary" or "point 2"
 * @param {boolean} [props.compact] - an icon only, for a row of fields
 */
export function useImprove({ part, text = '', path, label, compact = false }) {
  const { message } = App.useApp()
  const { cvId, applyValue } = useCvEditor()
  const { data: aiAvailable, isPending: isStatusPending } = useAiStatus()
  const improve = useImproveText()
  const [suggestion, setSuggestion] = useState(null)

  const reason = isStatusPending
    ? null
    : !aiAvailable
      ? 'AI is unavailable right now.'
      : text.trim().length < MIN_IMPROVE_LENGTH
        ? 'Write a little more first.'
        : null
  const disabled = isStatusPending || reason !== null

  const run = () =>
    improve.mutate(
      { cvId, part, text: text.trim() },
      {
        onSuccess: ({ text: improved }) => setSuggestion({ forText: text, improved }),
        onError: (error) => message.error(aiErrorMessage(error, 'Could not improve this.')),
      },
    )

  const use = () => {
    applyValue(path, suggestion.improved)
    setSuggestion(null)
  }

  const button = (
    <Tooltip title={reason}>
      {/* A disabled button swallows pointer events, so the tooltip needs a wrapper. */}
      <span>
        <Button
          size="small"
          className={styles.aiButton}
          icon={<Icon src={sparkleIcon} size={14} />}
          loading={improve.isPending}
          disabled={disabled}
          onClick={run}
          aria-label={`Improve ${label} with AI`}
        >
          {compact ? null : 'Improve with AI'}
        </Button>
      </span>
    </Tooltip>
  )

  // A suggestion belongs to the text it was made for: edit the text and it goes.
  const shown = suggestion && suggestion.forText === text ? suggestion : null
  const card = shown ? (
    <div className={styles.suggestion} aria-live="polite">
      <p className={styles.suggestionLabel}>Suggestion</p>
      <p className={styles.suggestionText}>{shown.improved}</p>
      <div className={styles.suggestionActions}>
        <Button size="small" type="primary" onClick={use}>
          Use this
        </Button>
        <Button size="small" onClick={() => setSuggestion(null)}>
          Dismiss
        </Button>
      </div>
    </div>
  ) : null

  return { button, suggestion: card }
}
