import { useState } from 'react'

import {
  Alert,
  App,
  Button,
  Checkbox,
  Col,
  ConfigProvider,
  Flex,
  Form,
  Input,
  InputNumber,
  Row,
  Select,
  Spin,
  Tooltip,
} from 'antd'
import { useNavigate, useParams } from 'react-router-dom'

import chevronDownIcon from '@/assets/icons/chevron-down.svg'
import sparkleIcon from '@/assets/icons/sparkle-16.svg'
import { wizardTheme } from '@/config/theme'
import { useAiStatus } from '@/features/ai'
import { useMyCompany } from '@/features/companies'
import { getApiErrorMessage } from '@/shared/api/getApiErrorMessage'
import Icon from '@/shared/components/Icon/Icon'

import JobPreviewCard from '../components/JobPreviewCard'
import JobStatusChip from '../components/JobStatusChip'
import OpenJobDialog from '../components/OpenJobDialog'
import SalaryGuide from '../components/SalaryGuide'
import { useCompanyJob, useCreateJob, useDraftJobDescription, useUpdateJob } from '../hooks/useJobs'
import { JOB_LEVELS, JOB_TYPES, MIN_DESCRIPTION, WORK_MODES } from '../lib/jobOptions'

import styles from './JobEditorPage.module.css'

// The backend's limits (backend/app/modules/jobs/schemas.py).
const TITLE_MAX = 150
const LOCATION_MAX = 100
const DESCRIPTION_MAX = 10_000
const REQUIREMENTS_MAX = 5_000
const SKILLS_MAX = 20
const SKILL_MAX = 50
const SALARY_MAX = 10_000_000
const OPENINGS_MAX = 50

const OPTIONAL = ['salary_min', 'salary_max', 'description', 'requirements', 'job_type', 'level']

// Four steps (#226): the role, the posting, skills and pay, review. Each
// step's own fields are what `handleContinue` validates before moving on.
const STEPS = [
  {
    title: 'The role',
    fields: ['title', 'location', 'work_mode', 'openings', 'job_type', 'level'],
  },
  { title: 'The posting', fields: ['description', 'requirements'] },
  { title: 'Skills and pay', fields: ['skills', 'salary_min', 'salary_max', 'referral_bonus'] },
  { title: 'Review', fields: [] },
]
const LAST_STEP = STEPS.length

/** Form values from a saved job; a new one starts on-site with one opening. */
function toFormValues(job) {
  if (!job) return { work_mode: 'on_site', openings: 1, skills: [], referral_bonus: false }
  return {
    title: job.title,
    location: job.location,
    work_mode: job.work_mode,
    openings: job.openings,
    salary_min: job.salary_min,
    salary_max: job.salary_max,
    job_type: job.job_type,
    level: job.level,
    skills: job.skills,
    description: job.description,
    requirements: job.requirements,
    referral_bonus: job.referral_bonus,
  }
}

/**
 * What to send: text trimmed, skills de-duplicated. An empty optional field
 * is left out of a new job and sent as null on an edit, which clears it.
 */
function toPayload(values, isNew) {
  const payload = {}
  Object.entries(values).forEach(([key, value]) => {
    const cleaned = typeof value === 'string' ? value.trim() : value
    const empty = cleaned === undefined || cleaned === null || cleaned === ''
    if (!empty) payload[key] = cleaned
    else if (!isNew && OPTIONAL.includes(key)) payload[key] = null
  })
  payload.skills = [...new Set((values.skills ?? []).map((skill) => skill.trim()).filter(Boolean))]
  return payload
}

/** Pydantic's field errors, put on the matching inputs. */
function fieldErrorsFrom(error) {
  const detail = error?.response?.data?.detail
  if (!Array.isArray(detail)) return []
  return detail
    .filter((item) => Array.isArray(item.loc) && item.loc.length > 1 && item.msg)
    .map((item) => ({ name: String(item.loc[item.loc.length - 1]), errors: [item.msg] }))
}

/**
 * A duplicate job (#227) comes back with a pointer to the existing one;
 * everything else is `detail` as plain text.
 */
function showSaveError(error, message) {
  const data = error?.response?.data
  if (data?.code === 'conflict' && data.existing_job_id) {
    message.error({
      content: (
        <span>
          {data.detail} <a href={`/company/jobs/${data.existing_job_id}`}>Open it</a>
        </span>
      ),
    })
    return
  }
  message.error(getApiErrorMessage(error, 'Could not save this job. Please try again.'))
}

/**
 * "Write with AI" (#141): fills description and requirements from the role's
 * title, level, type, work mode and skills. The recruiter edits before
 * saving - nothing here is written automatically.
 *
 * @param {object} props
 * @param {import('antd').FormInstance} props.form
 */
function WriteWithAiButton({ form }) {
  const { message, modal } = App.useApp()
  const { data: aiAvailable, isPending: isStatusPending } = useAiStatus()
  const draft = useDraftJobDescription()
  const title = Form.useWatch('title', { form, preserve: true })

  const run = () => {
    const values = form.getFieldsValue(['title', 'level', 'job_type', 'work_mode', 'skills'])
    draft.mutate(
      { ...values, title: values.title.trim() },
      {
        onSuccess: ({ description, requirements }) => {
          form.setFieldsValue({ description, requirements })
          message.success('Draft added below. Edit it before you save.')
        },
        onError: (error) =>
          message.error(getApiErrorMessage(error, 'AI is unavailable right now.')),
      },
    )
  }

  const write = () => {
    const { description, requirements } = form.getFieldsValue(['description', 'requirements'])
    if (description?.trim() || requirements?.trim()) {
      modal.confirm({
        title: 'Replace what you’ve written?',
        content: 'The AI draft replaces the description and requirements below.',
        okText: 'Replace',
        onOk: run,
      })
      return
    }
    run()
  }

  const disabled = isStatusPending || !aiAvailable || !title?.trim()
  const button = (
    <Button
      className={styles.aiButton}
      icon={<Icon src={sparkleIcon} size={16} />}
      loading={draft.isPending}
      disabled={disabled}
      onClick={write}
    >
      Write with AI
    </Button>
  )

  if (disabled && !draft.isPending) {
    return (
      <Tooltip title={!title?.trim() ? 'Add a job title first.' : 'AI is unavailable right now.'}>
        {/* A disabled button swallows pointer events, so the tooltip needs a wrapper. */}
        <span>{button}</span>
      </Tooltip>
    )
  }
  return button
}

/**
 * What a draft needs before it can go live (ADR 0025), with a link back to
 * the step that fixes it.
 *
 * @param {object} props
 * @param {{ label: string, step: number, done: boolean }[]} props.items
 */
function PublishChecklist({ items, onJumpTo }) {
  return (
    <div className={styles.checklist}>
      <h3 className={styles.checklistTitle}>Before this goes live</h3>
      <ul className={styles.checklistItems}>
        {items.map((item) => (
          <li key={item.label} className={styles.checklistItem}>
            <span className={item.done ? styles.checklistDone : styles.checklistMissing}>
              {item.done ? 'Done' : 'Missing'}
            </span>
            {item.label}
            {item.done ? null : (
              <Button
                type="link"
                className={styles.checklistLink}
                onClick={() => onJumpTo(item.step)}
              >
                Fix it
              </Button>
            )}
          </li>
        ))}
      </ul>
    </div>
  )
}

/**
 * Create a job (`/company/jobs/new`) or edit one (`/company/jobs/:jobId/edit`)
 * (#131, #226): a four-step wizard - the role, the posting, skills and pay,
 * then review - with a preview of the job page and, for a draft, a publish
 * checklist. A draft is saved as the recruiter moves between steps; "Back"
 * never loses what was typed, since every step shares one Form. Any save of
 * a published job needs the full posting: a description of 50+ characters, a
 * job type and a level (ADR 0025).
 *
 * @param {object} props
 * @param {import('../api/jobs.api').Job | null} props.job - null for a new job
 * @param {object} props.company
 * @param {boolean} props.readOnly - interviewers see the form, disabled
 */
function JobForm({ job, company, readOnly }) {
  const { message } = App.useApp()
  const navigate = useNavigate()
  const [form] = Form.useForm()
  const createJob = useCreateJob()
  const updateJob = useUpdateJob()
  const [step, setStep] = useState(1)
  // The job this wizard is building up, once the first step has saved it.
  const [savedJob, setSavedJob] = useState(job)
  // The draft "Publish" saved, handed to the publish dialog.
  const [publishing, setPublishing] = useState(null)
  // Which action is saving, for its spinner.
  const [savingAs, setSavingAs] = useState(null)

  const isDraft = !job || job.status === 'draft'
  // Editing an already-published job always needs the full posting.
  const strict = !isDraft
  const saving = createJob.isPending || updateJob.isPending
  const backToList = () => navigate('/company/jobs')
  const goTo = (nextStep) => {
    setStep(nextStep)
    window.scrollTo({ top: 0 })
  }

  // What a draft still needs before it can publish (ADR 0025); watched live
  // so the checklist and the Publish button stay in sync with the form.
  const jobType = Form.useWatch('job_type', { form, preserve: true })
  const level = Form.useWatch('level', { form, preserve: true })
  const description = Form.useWatch('description', { form, preserve: true })
  const jobTitle = Form.useWatch('title', { form, preserve: true })
  const jobSkills = Form.useWatch('skills', { form, preserve: true })
  const jobLocation = Form.useWatch('location', { form, preserve: true })
  const jobWorkMode = Form.useWatch('work_mode', { form, preserve: true })
  const checklist = [
    { label: 'Pick a job type', step: 1, done: Boolean(jobType) },
    { label: 'Pick a level', step: 1, done: Boolean(level) },
    {
      label: `Write at least ${MIN_DESCRIPTION} characters for the description`,
      step: 2,
      done: (description?.trim().length ?? 0) >= MIN_DESCRIPTION,
    },
  ]
  const canPublish = checklist.every((item) => item.done)

  /** A rule that only applies while editing an already-published job. */
  const whenPublished = (check, text) => () => ({
    validator: (_rule, value) =>
      strict && !check(value) ? Promise.reject(new Error(text)) : Promise.resolve(),
  })

  const persist = async (payload) => {
    const saved = savedJob
      ? await updateJob.mutateAsync({ id: savedJob.id, ...payload })
      : await createJob.mutateAsync(payload)
    setSavedJob(saved)
    return saved
  }

  const handleContinue = async () => {
    const { fields } = STEPS[step - 1]
    try {
      if (fields.length) await form.validateFields(fields)
    } catch {
      return // antd is showing the field errors
    }

    setSavingAs('next')
    try {
      await persist(toPayload(form.getFieldsValue(true), !savedJob))
      goTo(step + 1)
    } catch (error) {
      form.setFields(fieldErrorsFrom(error))
      showSaveError(error, message)
    } finally {
      setSavingAs(null)
    }
  }

  const handleSave = async (publish) => {
    setSavingAs(publish ? 'publish' : 'save')
    try {
      const saved = await persist(toPayload(form.getFieldsValue(true), !savedJob))
      if (publish) {
        setPublishing(saved)
        return
      }
      message.success(isDraft ? 'Draft saved.' : 'Changes saved.')
      backToList()
    } catch (error) {
      form.setFields(fieldErrorsFrom(error))
      showSaveError(error, message)
    } finally {
      setSavingAs(null)
    }
  }

  const current = STEPS[step - 1]
  const isReview = step === LAST_STEP

  return (
    <ConfigProvider theme={wizardTheme}>
      <Form
        form={form}
        layout="vertical"
        requiredMark={false}
        disabled={readOnly || saving}
        initialValues={toFormValues(job)}
        className={styles.form}
      >
        <div className={styles.heading}>
          <div className={styles.titleRow}>
            <h1 className={styles.title}>{job ? job.title : 'Post a job'}</h1>
            {job ? <JobStatusChip status={job.status} /> : null}
          </div>
          {readOnly ? null : (
            <div className={styles.actions}>
              <Button onClick={backToList} disabled={false}>
                Cancel
              </Button>
              {step > 1 ? <Button onClick={() => goTo(step - 1)}>Back</Button> : null}
              {isReview ? (
                isDraft ? (
                  <>
                    <Button onClick={() => handleSave(false)} loading={savingAs === 'save'}>
                      Save draft
                    </Button>
                    <Button
                      type="primary"
                      onClick={() => handleSave(true)}
                      loading={savingAs === 'publish'}
                      disabled={!canPublish}
                    >
                      Publish
                    </Button>
                  </>
                ) : (
                  <Button
                    type="primary"
                    onClick={() => handleSave(false)}
                    loading={savingAs === 'save'}
                  >
                    Save changes
                  </Button>
                )
              ) : (
                <Button type="primary" onClick={handleContinue} loading={savingAs === 'next'}>
                  Continue
                </Button>
              )}
            </div>
          )}
        </div>

        {readOnly ? (
          <Alert type="info" showIcon title="Interviewers can see jobs but not change them." />
        ) : (
          <p className={styles.stepIndicator}>
            Step {step} of {LAST_STEP} · {current.title}
          </p>
        )}

        {step === 1 || readOnly ? (
          <section className={styles.card}>
            <h2 className={styles.cardTitle}>The role</h2>
            <Form.Item
              name="title"
              label="Job title"
              rules={[{ required: true, whitespace: true, message: 'Add a job title' }]}
            >
              <Input placeholder="e.g. Software Engineer III" maxLength={TITLE_MAX} />
            </Form.Item>
            <Row gutter={12}>
              <Col xs={24} sm={12}>
                <Form.Item
                  name="location"
                  label="Location"
                  rules={[{ required: true, whitespace: true, message: 'Add a location' }]}
                >
                  <Input placeholder="e.g. Lahore" maxLength={LOCATION_MAX} />
                </Form.Item>
              </Col>
              <Col xs={12} sm={6}>
                <Form.Item name="work_mode" label="Work mode" rules={[{ required: true }]}>
                  <Select
                    options={WORK_MODES}
                    suffixIcon={<Icon src={chevronDownIcon} className={styles.fieldIcon} />}
                  />
                </Form.Item>
              </Col>
              <Col xs={12} sm={6}>
                <Form.Item name="openings" label="Openings" rules={[{ required: true }]}>
                  <InputNumber min={1} max={OPENINGS_MAX} className={styles.number} />
                </Form.Item>
              </Col>
            </Row>
            <Row gutter={12}>
              <Col xs={24} sm={12}>
                <Form.Item
                  name="job_type"
                  label="Job type"
                  rules={[whenPublished(Boolean, 'Pick a job type')]}
                >
                  <Select
                    options={JOB_TYPES}
                    placeholder="Full-time, part-time…"
                    allowClear
                    suffixIcon={<Icon src={chevronDownIcon} className={styles.fieldIcon} />}
                  />
                </Form.Item>
              </Col>
              <Col xs={24} sm={12}>
                <Form.Item
                  name="level"
                  label="Level"
                  rules={[whenPublished(Boolean, 'Pick a level')]}
                >
                  <Select
                    options={JOB_LEVELS}
                    placeholder="Intern to Lead"
                    allowClear
                    suffixIcon={<Icon src={chevronDownIcon} className={styles.fieldIcon} />}
                  />
                </Form.Item>
              </Col>
            </Row>
          </section>
        ) : null}

        {step === 2 || readOnly ? (
          <section className={styles.card}>
            <div className={styles.postingHeading}>
              <h2 className={styles.cardTitle}>The posting</h2>
              {readOnly ? null : <WriteWithAiButton form={form} />}
            </div>
            <Form.Item
              name="description"
              label="Description"
              rules={[
                whenPublished(
                  (value) => (value?.trim().length ?? 0) >= MIN_DESCRIPTION,
                  `Write at least ${MIN_DESCRIPTION} characters`,
                ),
              ]}
            >
              <Input.TextArea
                rows={8}
                maxLength={DESCRIPTION_MAX}
                showCount
                placeholder="What the team does, what this person will own, and why it matters."
              />
            </Form.Item>
            <Form.Item name="requirements" label="Requirements">
              <Input.TextArea
                rows={5}
                maxLength={REQUIREMENTS_MAX}
                showCount
                placeholder="Experience, skills and anything else a candidate needs."
              />
            </Form.Item>
          </section>
        ) : null}

        {step === 3 || readOnly ? (
          <section className={styles.card}>
            <h2 className={styles.cardTitle}>Skills and pay</h2>
            <Row gutter={12}>
              <Col xs={12}>
                <Form.Item name="salary_min" label="Salary from (PKR a month)">
                  <InputNumber min={0} max={SALARY_MAX} className={styles.number} />
                </Form.Item>
              </Col>
              <Col xs={12}>
                <Form.Item
                  name="salary_max"
                  label="Salary to (PKR a month)"
                  dependencies={['salary_min']}
                  rules={[
                    ({ getFieldValue }) => ({
                      validator: (_rule, max) => {
                        const min = getFieldValue('salary_min')
                        return typeof min === 'number' && typeof max === 'number' && min > max
                          ? Promise.reject(new Error('This is below the minimum'))
                          : Promise.resolve()
                      },
                    }),
                  ]}
                >
                  <InputNumber min={0} max={SALARY_MAX} className={styles.number} />
                </Form.Item>
              </Col>
            </Row>
            {readOnly ? null : (
              <SalaryGuide
                title={jobTitle}
                location={jobLocation}
                level={level}
                jobType={jobType}
                workMode={jobWorkMode}
                skills={jobSkills}
                onUse={({ low, high }) =>
                  form.setFieldsValue({ salary_min: low, salary_max: high })
                }
              />
            )}
            <Form.Item
              name="skills"
              label="Skills"
              extra={`Up to ${SKILLS_MAX}. Press Enter after each.`}
              rules={[
                {
                  validator: (_rule, skills = []) =>
                    skills.length > SKILLS_MAX
                      ? Promise.reject(new Error(`At most ${SKILLS_MAX} skills`))
                      : skills.some((skill) => skill.trim().length > SKILL_MAX)
                        ? Promise.reject(
                            new Error(`A skill can be at most ${SKILL_MAX} characters`),
                          )
                        : Promise.resolve(),
                },
              ]}
            >
              <Select mode="tags" placeholder="e.g. Python, React" open={false} />
            </Form.Item>
            <Form.Item name="referral_bonus" valuePropName="checked">
              <Checkbox>This job pays a referral bonus</Checkbox>
            </Form.Item>
          </section>
        ) : null}

        {isReview && !readOnly ? (
          <section className={styles.card}>
            <h2 className={styles.cardTitle}>Review</h2>
            <JobPreviewCard values={form.getFieldsValue(true)} company={company} />
            {isDraft ? <PublishChecklist items={checklist} onJumpTo={goTo} /> : null}
          </section>
        ) : null}
      </Form>

      <OpenJobDialog
        job={publishing}
        onClose={() => {
          // Cancelled: it stays a draft, already saved.
          if (publishing) message.info('Saved as a draft.')
          setPublishing(null)
        }}
        onDone={backToList}
      />
    </ConfigProvider>
  )
}

/** Loads the job (when editing) and the user's company role, then shows the form. */
function JobEditorPage() {
  const { jobId } = useParams()
  const { data: company, isPending: isCompanyPending } = useMyCompany()
  const {
    data: job,
    isPending: isJobPending,
    isError,
    refetch,
  } = useCompanyJob(jobId, { enabled: Boolean(jobId) })

  if (isCompanyPending || (jobId && isJobPending)) {
    return (
      <Flex justify="center" style={{ padding: 80 }}>
        <Spin size="large" />
      </Flex>
    )
  }

  if (!company) {
    return (
      <div className={styles.page}>
        <p className={styles.message}>Join or create your company to post jobs.</p>
      </div>
    )
  }

  if (jobId && isError) {
    return (
      <div className={styles.page}>
        <Alert
          type="error"
          showIcon
          title="Could not load this job."
          action={<Button onClick={() => refetch()}>Retry</Button>}
        />
      </div>
    )
  }

  const readOnly = company.my_role === 'interviewer'
  if (readOnly && !jobId) {
    return (
      <div className={styles.page}>
        <p className={styles.message}>
          Interviewers can’t post jobs. Ask a recruiter on your team.
        </p>
      </div>
    )
  }

  return (
    <div className={styles.page}>
      {/* key: a different job starts a fresh form. */}
      <JobForm
        key={jobId ?? 'new'}
        job={jobId ? job : null}
        company={company}
        readOnly={readOnly}
      />
    </div>
  )
}

export default JobEditorPage
