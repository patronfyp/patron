import { useRef, useState } from 'react'

import { App, Button, Progress } from 'antd'

import fileIcon from '@/assets/icons/file-20.svg'
import sparkleIcon from '@/assets/icons/sparkle-16.svg'
import trashIcon from '@/assets/icons/trash.svg'
import uploadIcon from '@/assets/icons/upload-22.svg'
import { useAiStatus } from '@/features/ai'
import { getApiErrorMessage } from '@/shared/api/getApiErrorMessage'
import Icon from '@/shared/components/Icon/Icon'

import { useRemoveCv, useReviewCv, useUpdateProfile, useUploadCv } from '../hooks/useProfile'

import styles from './CvStep.module.css'

function formatSize(bytes) {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

/** What a failed review call means, in plain words (#149, like TailorPanel's). */
function reviewErrorMessage(error) {
  const status = error?.response?.status
  if (status === 429) return "You've reached the AI limit for now. Try again in a while."
  if (status === 503) return 'AI is unavailable right now.'
  return getApiErrorMessage(error, 'Could not review this CV. Please try again.')
}

/** The score and how it was earned: fixed rules on the server, not the AI. */
function AtsScore({ score, checks }) {
  return (
    <div className={styles.reviewSection}>
      <p className={styles.atsScore}>ATS score: {score}/100</p>
      <Progress percent={score} showInfo={false} aria-label="ATS score" />
      <ul className={styles.atsChecks}>
        {checks.map((check) => (
          <li key={check.label}>
            <span className={styles.atsRow}>
              <span>{check.label}</span>
              <span>
                {check.points}/{check.max_points}
              </span>
            </span>
            {check.tip ? <span className={styles.atsTip}>{check.tip}</span> : null}
          </li>
        ))}
      </ul>
    </div>
  )
}

/** Feedback on the uploaded CV: a rule-based ATS score, then the AI's weak
 * sections, missing keywords, formatting issues, and skills to add - one tap
 * each, nothing added silently (#149). */
function ReviewPanel({ profile }) {
  const { message } = App.useApp()
  const review = useReviewCv()
  const updateProfile = useUpdateProfile()
  const [result, setResult] = useState(null)
  const [added, setAdded] = useState([])

  const run = () => {
    review.mutate(undefined, {
      onSuccess: (data) => {
        setResult(data)
        setAdded([])
      },
      onError: (error) => message.error(reviewErrorMessage(error)),
    })
  }

  const addSkill = (skill) => {
    updateProfile.mutate(
      { skills: [...profile.skills, skill] },
      {
        // Only once it is saved: after a failure the button stays, to retry.
        onSuccess: () => setAdded((now) => [...now, skill]),
        onError: (error) =>
          message.error(getApiErrorMessage(error, 'Could not add that skill. Please try again.')),
      },
    )
  }

  const toAdd = (result?.suggested_skills ?? []).filter((skill) => !added.includes(skill))

  return (
    <div className={styles.review}>
      <Button icon={<Icon src={sparkleIcon} size={14} />} loading={review.isPending} onClick={run}>
        {result ? 'Review again' : 'Get AI feedback'}
      </Button>

      {result ? (
        <div className={styles.reviewResult} aria-live="polite">
          <AtsScore score={result.ats_score} checks={result.ats_checks} />

          {result.weak_sections.length > 0 ? (
            <div className={styles.reviewSection}>
              <p className={styles.reviewLabel}>Weak sections</p>
              <ul className={styles.reviewList}>
                {result.weak_sections.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>
          ) : null}

          {result.missing_keywords.length > 0 ? (
            <div className={styles.reviewSection}>
              <p className={styles.reviewLabel}>Missing keywords</p>
              <ul className={styles.reviewList}>
                {result.missing_keywords.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>
          ) : null}

          {result.formatting_issues.length > 0 ? (
            <div className={styles.reviewSection}>
              <p className={styles.reviewLabel}>Formatting</p>
              <ul className={styles.reviewList}>
                {result.formatting_issues.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>
          ) : null}

          {toAdd.length > 0 ? (
            <div className={styles.reviewSection}>
              <p className={styles.reviewLabel}>Skills found in your CV</p>
              <div className={styles.reviewChips}>
                {toAdd.map((skill) => (
                  <Button
                    key={skill}
                    size="small"
                    aria-label={`Add ${skill} to my skills`}
                    loading={updateProfile.isPending}
                    onClick={() => addSkill(skill)}
                  >
                    {`+ ${skill}`}
                  </Button>
                ))}
              </div>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  )
}

/**
 * Step 5 - upload a CV (Figma 65:354), saved as soon as it's picked, with
 * optional AI feedback once it's a PDF (#149).
 *
 * @param {object} props
 * @param {import('../api/onboarding.api').Profile} props.profile
 */
function CvStep({ profile }) {
  const { message } = App.useApp()
  const fileInput = useRef(null)
  const [isDragging, setIsDragging] = useState(false)
  const uploadCv = useUploadCv()
  const removeCv = useRemoveCv()
  const { data: aiAvailable } = useAiStatus()
  const cv = profile.cv

  function upload(file) {
    if (!file) return
    uploadCv.mutate(file, {
      onError: (error) =>
        message.error(getApiErrorMessage(error, 'Could not upload the CV. Please try again.')),
    })
  }

  return (
    <div className={styles.fields}>
      <button
        type="button"
        className={`${styles.dropzone} ${isDragging ? styles.dragging : ''}`}
        onClick={() => fileInput.current?.click()}
        onDragOver={(event) => {
          event.preventDefault()
          setIsDragging(true)
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={(event) => {
          event.preventDefault()
          setIsDragging(false)
          upload(event.dataTransfer.files?.[0])
        }}
        disabled={uploadCv.isPending}
      >
        <span className={styles.uploadTile}>
          <Icon src={uploadIcon} size={22} />
        </span>
        <span className={styles.dropTitle}>
          {uploadCv.isPending
            ? 'Uploading…'
            : cv
              ? 'Drop a new CV to replace'
              : 'Drop your CV here, or click to choose'}
        </span>
        <span className={styles.dropHint}>PDF or DOCX, up to 5 MB</span>
      </button>
      <input
        ref={fileInput}
        type="file"
        accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        className={styles.fileInput}
        onChange={(event) => {
          upload(event.target.files?.[0])
          event.target.value = ''
        }}
        aria-label="CV file"
      />

      {cv ? (
        <div className={styles.file}>
          <span className={styles.fileTile}>
            <Icon src={fileIcon} size={20} />
          </span>
          <span className={styles.fileText}>
            <span className={styles.fileRow}>
              <span className={styles.fileName}>{cv.filename}</span>
              <span className={styles.fileSize}>{formatSize(cv.size_bytes)}</span>
            </span>
            <span className={styles.progress}>
              <span className={styles.progressFill} />
            </span>
          </span>
          <Button
            type="text"
            className={styles.trash}
            onClick={() => removeCv.mutate()}
            loading={removeCv.isPending}
            aria-label="Remove CV"
          >
            <Icon src={trashIcon} size={14} />
          </Button>
        </div>
      ) : null}

      {/* Keyed by upload: feedback on a replaced CV must not stay up. */}
      {cv && aiAvailable && cv.filename.toLowerCase().endsWith('.pdf') ? (
        <ReviewPanel key={cv.uploaded_at} profile={profile} />
      ) : null}
    </div>
  )
}

export default CvStep
