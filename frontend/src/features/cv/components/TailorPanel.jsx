import { useEffect, useState } from 'react'

import { App, Button, Form, Select } from 'antd'

import sparkleIcon from '@/assets/icons/sparkle-16.svg'
import Icon from '@/shared/components/Icon/Icon'

import { useOpenJobs, useTailorCv } from '../hooks/useCvAi'
import { aiErrorMessage } from '../lib/aiMessages'
import { useCvEditor } from '../lib/cvEditorContext'
import { CV_LIMITS } from '../lib/cvLimits'

import styles from './TailorPanel.module.css'

const SEARCH_DELAY_MS = 300

/** Open jobs, searched as you type. */
function JobSelect({ value, onChange }) {
  const [text, setText] = useState('')
  const [query, setQuery] = useState('')
  useEffect(() => {
    const timer = setTimeout(() => setQuery(text), SEARCH_DELAY_MS)
    return () => clearTimeout(timer)
  }, [text])
  const { data: jobs, isError } = useOpenJobs(query)

  return (
    <Select
      showSearch
      allowClear
      aria-label="Job to tailor for"
      placeholder="Search open jobs"
      value={value}
      onChange={onChange}
      onSearch={setText}
      onBlur={() => setText('')}
      filterOption={false}
      notFoundContent={isError ? 'Couldn’t load jobs.' : 'No open jobs match.'}
      options={(jobs ?? []).map((job) => ({
        value: job.id,
        label: `${job.title} · ${job.company.name}`,
      }))}
      className={styles.select}
    />
  )
}

/** What the tailoring found: the score, the skills behind it, and the AI's advice. */
function Result({ result }) {
  const { applyValue } = useCvEditor()
  const form = Form.useFormInstance()
  const [added, setAdded] = useState([])
  const { match, matched_skills: matched, missing_skills: missing, advice } = result

  const addSkills = (skills) => {
    const current = form.getFieldValue('skills') ?? []
    const have = new Set(current.map((skill) => skill.toLowerCase()))
    const fresh = skills.filter((skill) => !have.has(skill.toLowerCase()))
    applyValue(['skills'], [...current, ...fresh].slice(0, CV_LIMITS.skills))
    setAdded((now) => [...now, ...skills])
  }

  const toAdd = (advice?.skills_to_add ?? []).filter((skill) => !added.includes(skill))

  return (
    <div className={styles.result} aria-live="polite">
      <p className={styles.score}>
        {match === null
          ? 'No score yet: add skills to this CV to see how well it fits.'
          : `${match}% match`}
      </p>
      {matched.length > 0 ? (
        <p className={styles.line}>
          <span className={styles.lineLabel}>You have:</span> {matched.join(', ')}
        </p>
      ) : null}
      {missing.length > 0 ? (
        <p className={styles.line}>
          <span className={styles.lineLabel}>Still missing:</span> {missing.join(', ')}
        </p>
      ) : null}

      {advice === null ? (
        <p className={styles.line}>AI is unavailable right now. The score above is still real.</p>
      ) : (
        <>
          {advice.summary ? (
            <div className={styles.advice}>
              <p className={styles.adviceLabel}>A summary for this job</p>
              <p className={styles.adviceText}>{advice.summary}</p>
              <Button size="small" onClick={() => applyValue(['summary'], advice.summary)}>
                Use as my summary
              </Button>
            </div>
          ) : null}
          {toAdd.length > 0 ? (
            <div className={styles.advice}>
              <p className={styles.adviceLabel}>Skills the job lists that your CV doesn’t</p>
              <div className={styles.chips}>
                {toAdd.map((skill) => (
                  <Button
                    key={skill}
                    size="small"
                    aria-label={`Add ${skill} to my skills`}
                    onClick={() => addSkills([skill])}
                  >
                    {`+ ${skill}`}
                  </Button>
                ))}
                {toAdd.length > 1 ? (
                  <Button size="small" type="link" onClick={() => addSkills(toAdd)}>
                    Add all
                  </Button>
                ) : null}
              </div>
            </div>
          ) : null}
          {advice.suggestions.length > 0 ? (
            <div className={styles.advice}>
              <p className={styles.adviceLabel}>Suggestions</p>
              <ul className={styles.tips}>
                {advice.suggestions.map((tip) => (
                  <li key={tip}>{tip}</li>
                ))}
              </ul>
            </div>
          ) : null}
        </>
      )}
    </div>
  )
}

/**
 * "Tailor for a job": pick an open job and see how well this CV fits it, with
 * the AI's suggestions to bring it closer. Nothing is changed until the user
 * takes a suggestion. The AI reads the *saved* CV, so what is on screen is
 * saved first.
 */
function TailorPanel() {
  const { message } = App.useApp()
  const { cvId, ensureSaved } = useCvEditor()
  const [jobId, setJobId] = useState(undefined)
  const tailor = useTailorCv()
  const [result, setResult] = useState(null)

  const choose = (id) => {
    setJobId(id)
    setResult(null)
  }

  const run = async () => {
    if (!(await ensureSaved())) return
    tailor.mutate(
      { cvId, jobId },
      {
        onSuccess: setResult,
        onError: (error) =>
          message.error(
            error?.response?.status === 404
              ? 'That job isn’t open any more.'
              : aiErrorMessage(error, 'Could not tailor this CV. Please try again.'),
          ),
      },
    )
  }

  return (
    <div className={styles.panel}>
      <JobSelect value={jobId} onChange={choose} />
      <Button
        icon={<Icon src={sparkleIcon} size={14} />}
        className={styles.run}
        disabled={!jobId}
        loading={tailor.isPending}
        onClick={run}
      >
        Tailor my CV
      </Button>
      {result ? <Result key={jobId} result={result} /> : null}
    </div>
  )
}

export default TailorPanel
