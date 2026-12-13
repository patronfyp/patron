import { useState } from 'react'

import { App, Button, Form, Input } from 'antd'

import sparkleIcon from '@/assets/icons/sparkle-16.svg'
import Icon from '@/shared/components/Icon/Icon'

import { useBuildCv } from '../hooks/useCvAi'
import { aiErrorMessage } from '../lib/aiMessages'
import { useCvEditor } from '../lib/cvEditorContext'
import { mergeEntries, mergeSkills } from '../lib/mergeBuilt'

import styles from './WriteWithAi.module.css'

const MIN_NOTES = 30

function Drafted({ title, entries }) {
  if (entries.length === 0) return null
  return (
    <div className={styles.item}>
      <p className={styles.label}>{title}</p>
      {entries.map((entry) => (
        <div key={`${entry.title}-${entry.organisation}`}>
          <p className={styles.text}>
            {[entry.title, entry.organisation].filter(Boolean).join(' · ')}
          </p>
          <ul className={styles.after}>
            {entry.bullets.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  )
}

/**
 * "Tell me what you have done": a few lines in any words become jobs, projects,
 * skills and a summary. Shown first; added only when the person says so.
 */
function BuildFromNotes({ disabled }) {
  const { message } = App.useApp()
  const { cvId, applyValue, ensureSaved } = useCvEditor()
  const form = Form.useFormInstance()
  const build = useBuildCv()
  const [notes, setNotes] = useState('')
  const [draft, setDraft] = useState(null)
  const [added, setAdded] = useState(false)

  const run = async () => {
    if (!(await ensureSaved())) return
    build.mutate(
      { cvId, notes: notes.trim() },
      {
        onSuccess: (next) => {
          setDraft(next)
          setAdded(false)
        },
        onError: (error) =>
          message.error(aiErrorMessage(error, 'Could not build from this. Please try again.')),
      },
    )
  }

  const add = () => {
    for (const list of ['experience', 'projects']) {
      if (draft[list].length) {
        applyValue([list], mergeEntries(form.getFieldValue(list), draft[list]))
      }
    }
    if (draft.skills.length) {
      applyValue(['skills'], mergeSkills(form.getFieldValue('skills'), draft.skills))
    }
    if (draft.summary) applyValue(['summary'], draft.summary)
    setAdded(true)
  }

  const empty = draft && !draft.summary && !draft.experience.length && !draft.projects.length

  return (
    <div className={styles.questions}>
      <label className={styles.question} htmlFor="cv-notes">
        <span>Or tell me what you have done, in your own words</span>
        <Input.TextArea
          id="cv-notes"
          rows={4}
          maxLength={2000}
          value={notes}
          onChange={(event) => setNotes(event.target.value)}
          placeholder="e.g. I interned at Nexa Labs, June to August 2025, built a reporting API in Django. I also made a marketplace app with React, used by 300 students."
        />
      </label>
      <Button
        className={styles.run}
        icon={<Icon src={sparkleIcon} size={14} />}
        disabled={disabled || notes.trim().length < MIN_NOTES}
        loading={build.isPending}
        onClick={run}
      >
        Build my CV from this
      </Button>
      {added ? (
        <p className={styles.muted}>Added to your CV. Check it, then edit anything.</p>
      ) : null}
      {draft && !added ? (
        <div aria-live="polite" className={styles.result}>
          {empty ? (
            <p className={styles.muted}>
              Tell me a bit more: where you worked or what you built, and with what.
            </p>
          ) : (
            <>
              {draft.summary ? (
                <div className={styles.item}>
                  <p className={styles.label}>Summary</p>
                  <p className={styles.text}>{draft.summary}</p>
                </div>
              ) : null}
              <Drafted title="Experience" entries={draft.experience} />
              <Drafted title="Projects" entries={draft.projects} />
              {draft.skills.length ? (
                <div className={styles.item}>
                  <p className={styles.label}>Skills</p>
                  <p className={styles.text}>{draft.skills.join(', ')}</p>
                </div>
              ) : null}
              <Button type="primary" onClick={add}>
                Add to my CV
              </Button>
            </>
          )}
        </div>
      ) : null}
    </div>
  )
}

export default BuildFromNotes
