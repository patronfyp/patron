import { useState } from 'react'

import { App, Button, Form, Input } from 'antd'

import sparkleIcon from '@/assets/icons/sparkle-16.svg'
import { useAiStatus } from '@/features/ai'
import Icon from '@/shared/components/Icon/Icon'

import { useWriteCv } from '../hooks/useCvAi'
import { aiErrorMessage } from '../lib/aiMessages'
import { useCvEditor } from '../lib/cvEditorContext'

import BuildFromNotes from './BuildFromNotes'
import styles from './WriteWithAi.module.css'

const MAX_ANSWERS = 5

const clean = (bullets) => (bullets ?? []).map((line) => line?.trim()).filter(Boolean)

function Lines({ lines, muted }) {
  if (lines.length === 0) return <p className={styles.muted}>Nothing written yet.</p>
  return (
    <ul className={muted ? styles.before : styles.after}>
      {lines.map((line, index) => (
        <li key={`${index}-${line}`}>{line}</li>
      ))}
    </ul>
  )
}

/** The suggested summary and bullets, each next to what is there now. */
function Suggestions({ result }) {
  const { message } = App.useApp()
  const { applyValue } = useCvEditor()
  const form = Form.useFormInstance()
  const [used, setUsed] = useState([])

  const applySummary = () => {
    applyValue(['summary'], result.summary)
    setUsed((now) => [...now, 'summary'])
  }

  // Only onto the bullets it was written from: an edit made since wins.
  const applyEntry = (entry) => {
    const current = clean(form.getFieldValue([entry.section, entry.index, 'bullets']))
    if (JSON.stringify(current) !== JSON.stringify(clean(entry.before))) {
      message.warning(`You changed “${entry.title}” since. Write again for a fresh suggestion.`)
      return
    }
    applyValue([entry.section, entry.index, 'bullets'], entry.after)
    setUsed((now) => [...now, `${entry.section}-${entry.index}`])
  }

  const entries = result.entries.filter((e) => !used.includes(`${e.section}-${e.index}`))
  const summary = used.includes('summary') ? null : result.summary
  const left = entries.length + (summary ? 1 : 0)

  if (left === 0) {
    return (
      <p className={styles.muted}>
        {used.length ? 'Added to your CV.' : 'The AI had nothing better to suggest.'}
      </p>
    )
  }

  return (
    <div className={styles.suggestions}>
      {left > 1 ? (
        <Button
          type="primary"
          size="small"
          onClick={() => {
            if (summary) applySummary()
            entries.forEach(applyEntry)
          }}
        >
          Use all
        </Button>
      ) : null}
      {summary ? (
        <div className={styles.item}>
          <p className={styles.label}>Summary</p>
          <p className={styles.text}>{summary}</p>
          <Button size="small" onClick={applySummary} aria-label="Use this summary">
            Use
          </Button>
        </div>
      ) : null}
      {entries.map((entry) => (
        <div key={`${entry.section}-${entry.index}`} className={styles.item}>
          <p className={styles.label}>{entry.title}</p>
          <Lines lines={entry.before} muted />
          <Lines lines={entry.after} />
          <Button
            size="small"
            onClick={() => applyEntry(entry)}
            aria-label={`Use the new points for ${entry.title}`}
          >
            Use
          </Button>
        </div>
      ))}
    </div>
  )
}

/** What only the person knows. Their answers go back for another pass. */
function Questions({ questions, onAnswer, busy }) {
  const [answers, setAnswers] = useState({})
  const given = questions
    .map((question) => ({ question, answer: (answers[question] ?? '').trim() }))
    .filter((item) => item.answer)
    .slice(0, MAX_ANSWERS)

  return (
    <div className={styles.questions}>
      <p className={styles.label}>Answer any of these to make it stronger</p>
      {questions.map((question) => (
        <label key={question} className={styles.question}>
          <span>{question}</span>
          <Input
            maxLength={300}
            value={answers[question] ?? ''}
            onChange={(event) => setAnswers((now) => ({ ...now, [question]: event.target.value }))}
            // Enter would submit the CV form around this.
            onPressEnter={(event) => event.preventDefault()}
          />
        </label>
      ))}
      <Button disabled={given.length === 0} loading={busy} onClick={() => onAnswer(given)}>
        Write again with my answers
      </Button>
    </div>
  )
}

/**
 * "Write with AI": one click reads the whole CV and suggests a summary and
 * better bullets, then asks for the facts it is missing instead of inventing
 * them. Nothing changes until the user takes a suggestion.
 */
function WriteWithAi() {
  const { message } = App.useApp()
  const { cvId, ensureSaved } = useCvEditor()
  const { data: available } = useAiStatus()
  const write = useWriteCv()
  const [result, setResult] = useState(null)
  // A new number per answer, so "used" marks start again with new suggestions.
  const [round, setRound] = useState(0)

  const run = async (answers = []) => {
    if (!(await ensureSaved())) return
    write.mutate(
      { cvId, answers },
      {
        onSuccess: (next) => {
          setResult(next)
          setRound((n) => n + 1)
        },
        onError: (error) =>
          message.error(aiErrorMessage(error, 'Could not write this CV. Please try again.')),
      },
    )
  }

  return (
    <div className={styles.panel}>
      <p className={styles.muted}>
        Fill in your jobs, projects and skills, even roughly. The AI writes the summary and sharpens
        the bullets, and asks you for numbers instead of making them up.
      </p>
      <Button
        className={styles.run}
        icon={<Icon src={sparkleIcon} size={14} />}
        disabled={available === false}
        loading={write.isPending}
        onClick={() => run()}
      >
        Write my CV with AI
      </Button>
      {available === false ? <p className={styles.muted}>AI is unavailable right now.</p> : null}
      <BuildFromNotes disabled={available === false} />
      {result ? (
        <div aria-live="polite" className={styles.result}>
          <Suggestions key={round} result={result} />
          {result.questions.length ? (
            <Questions
              key={`q-${round}`}
              questions={result.questions}
              busy={write.isPending}
              onAnswer={run}
            />
          ) : null}
        </div>
      ) : null}
    </div>
  )
}

export default WriteWithAi
