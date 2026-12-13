import { useDeferredValue, useEffect, useMemo, useRef, useState } from 'react'

import {
  Alert,
  App,
  Button,
  Col,
  ConfigProvider,
  Flex,
  Form,
  Input,
  Modal,
  Row,
  Segmented,
  Select,
  Spin,
} from 'antd'
import { Link, useParams, useSearchParams } from 'react-router-dom'

import arrowLeftIcon from '@/assets/icons/arrow-left.svg'
import chevronDownIcon from '@/assets/icons/chevron-down.svg'
import plusIcon from '@/assets/icons/plus-12.svg'
import trashIcon from '@/assets/icons/trash.svg'
import { wizardTheme } from '@/config/theme'
import { SkillsSelect } from '@/features/skills'
import { getApiErrorMessage } from '@/shared/api/getApiErrorMessage'
import Icon from '@/shared/components/Icon/Icon'

import AtsReport from '../components/AtsReport'
import BulletList from '../components/BulletList'
import CvPreview from '../components/CvPreview'
import EntryList from '../components/EntryList'
import { useImprove } from '../components/ImproveWithAi'
import RecommendationPicker from '../components/RecommendationPicker'
import SectionsPanel from '../components/SectionsPanel'
import TailorPanel from '../components/TailorPanel'
import WriteWithAi from '../components/WriteWithAi'
import { useCv, useDownloadCvPdf, useSaveCv, useUpdateCv } from '../hooks/useCvs'
import { useReceivedRecommendations } from '../hooks/useReceivedRecommendations'
import { CvEditorContext } from '../lib/cvEditorContext'
import { fieldErrorsFrom, toCvData, toFormValues } from '../lib/cvForm'
import { CV_LIMITS, CV_TEMPLATES, ENTRY_SECTIONS } from '../lib/cvLimits'

import styles from './CvEditorPage.module.css'

// The editor saves after a pause in typing, not on every keystroke (ADR
// 0030: "the editor saves after a pause, so it stays far below" the rate
// limit).
const AUTOSAVE_DELAY_MS = 1500
// Session-only, as ADR 0030 decided: "the editor has undo for the session",
// not an edit history on the server.
const UNDO_LIMIT = 50

/** A titled card on the page, with an optional count against its limit. */
function Section({ title, count, children }) {
  return (
    <section className={styles.card} aria-label={title}>
      <h2 className={styles.cardTitle}>
        {title}
        {count ? <span className={styles.count}>{count}</span> : null}
      </h2>
      {children}
    </section>
  )
}

/** "Write with AI", scrolled into view for a CV made "with AI" (?ai=1). */
function AiSection() {
  const [params] = useSearchParams()
  const ref = useRef(null)
  const wanted = params.get('ai') === '1'
  useEffect(() => {
    if (wanted) ref.current?.scrollIntoView({ block: 'start' })
  }, [wanted])
  return (
    <div ref={ref}>
      <Section title="Write with AI">
        <WriteWithAi />
      </Section>
    </div>
  )
}

/** "3/20" from a Form.List's current length. */
function ListCount({ name, max }) {
  return (
    <Form.Item noStyle shouldUpdate={(before, after) => before[name] !== after[name]}>
      {({ getFieldValue }) => (
        <span className={styles.count}>{`${(getFieldValue(name) ?? []).length}/${max}`}</span>
      )}
    </Form.Item>
  )
}

function SectionTitle({ title, name, max }) {
  return (
    <>
      {title} <ListCount name={name} max={max} />
    </>
  )
}

/** Links under the name: up to 5. */
function LinksList() {
  return (
    <Form.List name={['basics', 'links']}>
      {(fields, { add, remove }) => (
        <div className={styles.inlineList}>
          {fields.map((field, index) => (
            <div key={field.key} className={styles.inlineRow}>
              <Form.Item name={field.name} className={styles.inlineItem}>
                <Input
                  aria-label={`Link ${index + 1}`}
                  maxLength={CV_LIMITS.link}
                  placeholder="github.com/you"
                />
              </Form.Item>
              <Button
                type="text"
                aria-label={`Remove link ${index + 1}`}
                icon={<Icon src={trashIcon} size={14} />}
                onClick={() => remove(field.name)}
              />
            </div>
          ))}
          <Button
            type="link"
            className={styles.addLink}
            icon={<Icon src={plusIcon} size={12} />}
            disabled={fields.length >= CV_LIMITS.links}
            onClick={() => add('')}
          >
            Add a link
          </Button>
        </div>
      )}
    </Form.List>
  )
}

function LanguagesList() {
  return (
    <Form.List name="languages">
      {(fields, { add, remove }) => (
        <div className={styles.inlineList}>
          {fields.map((field, index) => (
            <div key={field.key} className={styles.inlineRow}>
              <Form.Item name={[field.name, 'name']} className={styles.inlineItem}>
                <Input
                  aria-label={`Language ${index + 1}`}
                  maxLength={CV_LIMITS.language}
                  placeholder="English"
                />
              </Form.Item>
              <Form.Item name={[field.name, 'level']} className={styles.inlineItem}>
                <Input
                  aria-label={`Level of language ${index + 1}`}
                  maxLength={CV_LIMITS.language}
                  placeholder="Fluent"
                />
              </Form.Item>
              <Button
                type="text"
                aria-label={`Remove language ${index + 1}`}
                icon={<Icon src={trashIcon} size={14} />}
                onClick={() => remove(field.name)}
              />
            </div>
          ))}
          <Button
            className={styles.add}
            icon={<Icon src={plusIcon} size={12} />}
            disabled={fields.length >= CV_LIMITS.languages}
            onClick={() => add({ name: '', level: '' })}
          >
            Add a language
          </Button>
        </div>
      )}
    </Form.List>
  )
}

function CustomSections() {
  return (
    <Form.List name="custom">
      {(fields, { add, remove }) => (
        <div className={styles.inlineList}>
          {fields.map((field, index) => (
            <fieldset key={field.key} className={styles.entry}>
              <legend className={styles.legend}>{`Section ${index + 1}`}</legend>
              <Button
                type="text"
                className={styles.remove}
                aria-label={`Remove section ${index + 1}`}
                icon={<Icon src={trashIcon} size={14} />}
                onClick={() => remove(field.name)}
              />
              <Form.Item name={[field.name, 'heading']} label="Heading">
                <Input maxLength={CV_LIMITS.customHeading} placeholder="e.g. Volunteering" />
              </Form.Item>
              <BulletList
                name={[field.name, 'bullets']}
                basePath={['custom', field.name, 'bullets']}
                label="Points"
              />
            </fieldset>
          ))}
          <Button
            className={styles.add}
            icon={<Icon src={plusIcon} size={12} />}
            disabled={fields.length >= CV_LIMITS.custom}
            onClick={() => add({ heading: '', bullets: [] })}
          >
            Add a section
          </Button>
        </div>
      )}
    </Form.List>
  )
}

/** The summary box, with "Improve with AI" under it. */
function SummaryField() {
  const text = Form.useWatch('summary')
  const { button, suggestion } = useImprove({
    part: 'summary',
    text,
    path: ['summary'],
    label: 'summary',
  })
  return (
    <>
      <Form.Item name="summary" label="A few lines about you">
        <Input.TextArea
          autoSize={{ minRows: 3, maxRows: 8 }}
          maxLength={CV_LIMITS.summary}
          showCount
          placeholder="What you do, what you're good at, and what you're looking for."
        />
      </Form.Item>
      <div className={styles.aiRow}>
        {button}
        {suggestion}
      </div>
    </>
  )
}

/**
 * The preview, following the form. It watches the form itself, so typing
 * re-renders only this, not every field; and it lags a beat behind the
 * keystrokes so typing stays smooth.
 *
 * @param {{ form: import('antd').FormInstance, initial: import('../api/cv.api').CvData, saved: import('../api/cv.api').Cv }} props
 */
function LivePreview({ form, initial, saved }) {
  const values = Form.useWatch([], form, { preserve: true })
  const liveValues = useDeferredValue(values)
  const data = useMemo(
    () => toCvData(liveValues ?? toFormValues(initial), saved.data),
    [liveValues, initial, saved.data],
  )
  // The chosen ones, as the preview prints them. The server resolved those
  // already saved (with how the two know each other); one chosen a moment ago
  // has no such line until it is saved, so it is shown from the list I pick from.
  const { data: received } = useReceivedRecommendations()
  const recommendations = useMemo(() => {
    const saved_ = new Map(saved.recommendations.map((item) => [item.id, item]))
    const picked = new Map((received ?? []).map((item) => [item.id, item]))
    return data.recommendations.flatMap((id) => {
      if (saved_.has(id)) return [saved_.get(id)]
      const item = picked.get(id)
      if (!item) return []
      return [
        {
          id,
          recommender: item.endorser,
          relationship: null,
          recommendation: item.recommendation ?? '',
        },
      ]
    })
  }, [data.recommendations, saved.recommendations, received])
  return (
    <CvPreview
      data={data}
      template={saved.template}
      marks={saved.marks}
      saved={saved.data}
      recommendations={recommendations}
    />
  )
}

/**
 * The CV's form. Saving sends the whole content with the version it started
 * from; if the CV was saved somewhere else meanwhile (a 409), the user picks
 * which copy to keep (ADR 0030 decision 5). Edits auto-save after a pause,
 * flushed at once if the user leaves first; Undo is session-only (ADR 0030).
 *
 * @param {{ cv: import('../api/cv.api').Cv }} props
 */
function CvForm({ cv }) {
  const { message } = App.useApp()
  const [form] = Form.useForm()
  const saveCv = useSaveCv()
  const updateCv = useUpdateCv()
  // The last copy the server gave us: its version goes with the next save,
  // and its layout and recommendations are kept as they are.
  const [saved, setSaved] = useState(cv)
  const [conflict, setConflict] = useState(null)
  const [dirty, setDirty] = useState(false)
  // The undo history lives in a ref, so `undo` reads and changes it directly
  // instead of doing side effects inside a state updater; the count is state
  // only so the Undo button knows when to enable.
  const undoStackRef = useRef([])
  const [undoCount, setUndoCount] = useState(0)
  // On a narrow screen the form and the preview take turns; wide, both show.
  const [pane, setPane] = useState('edit')

  // Refs so the debounce timer and the flush-on-leave effect always act on
  // the latest values, not the ones from the render that scheduled them.
  const savedRef = useRef(saved)
  const conflictRef = useRef(conflict)
  const dirtyRef = useRef(dirty)
  const previousValuesRef = useRef(toFormValues(cv.data))
  const autosaveTimerRef = useRef(null)

  useEffect(() => {
    savedRef.current = saved
    conflictRef.current = conflict
    dirtyRef.current = dirty
  }, [saved, conflict, dirty])

  // The save in flight, if any, so something that needs the CV saved (the PDF)
  // can wait for it instead of starting a second save from the same version.
  const inflightRef = useRef(null)

  /**
   * Save the form. Resolves true when saved, false when not (a conflict, or
   * an error). `silent` skips the "CV saved." message and shows no errors,
   * for auto-save; `loud` shows errors even then.
   */
  const send = (base, version, { silent = false, loud = false } = {}) => {
    const attempt = saveCv
      .mutateAsync({ id: cv.id, version, data: toCvData(form.getFieldsValue(true), base.data) })
      .then((next) => {
        // The refs first, not only the state: whoever was waiting for this save
        // (the PDF) carries on before React has rendered again, and must not
        // see the old version or the old "unsaved" flag.
        savedRef.current = next
        conflictRef.current = null
        dirtyRef.current = false
        setSaved(next)
        setConflict(null)
        setDirty(false)
        if (!silent) message.success('CV saved.')
        return true
      })
      .catch((error) => {
        if (error?.response?.data?.code === 'cv_version_conflict') {
          conflictRef.current = error.response.data.current
          setConflict(error.response.data.current)
          return false
        }
        if (!silent || loud) {
          form.setFields(fieldErrorsFrom(error))
          message.error(getApiErrorMessage(error, 'Could not save this CV. Please try again.'))
        }
        return false
      })
      .finally(() => {
        if (inflightRef.current === attempt) inflightRef.current = null
      })
    inflightRef.current = attempt
    return attempt
  }

  const downloadPdf = useDownloadCvPdf()

  /**
   * Save what is on screen, so something that reads the saved CV (the PDF,
   * the AI) sees it. Resolves true when the saved CV is up to date; false on a
   * conflict (the dialog opens) or an error (shown).
   */
  const ensureSaved = async () => {
    if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current)
    if (inflightRef.current) await inflightRef.current
    if (conflictRef.current) return false
    if (dirtyRef.current) {
      return send(savedRef.current, savedRef.current.version, { silent: true, loud: true })
    }
    return true
  }

  /** Set a field from code the way typing would: the preview, the undo history and the auto-save all see it. */
  const applyValue = (path, value) => {
    form.setFieldValue(path, value)
    onValuesChange(null, form.getFieldsValue(true))
  }

  /** The PDF is made from the saved CV, so what is on screen is saved first. */
  const downloadCurrentPdf = async () => {
    if (!(await ensureSaved())) return
    downloadPdf.mutate(cv.id, {
      onError: (error) =>
        message.error(getApiErrorMessage(error, 'Could not make the PDF. Please try again.')),
    })
  }

  const save = async () => {
    try {
      await form.validateFields()
    } catch {
      return
    }
    if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current)
    send(saved, saved.version)
  }

  const autosave = async () => {
    if (conflictRef.current || saveCv.isPending) return
    try {
      await form.validateFields()
    } catch {
      return
    }
    send(savedRef.current, savedRef.current.version, { silent: true })
  }

  const scheduleAutosave = () => {
    if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current)
    autosaveTimerRef.current = setTimeout(autosave, AUTOSAVE_DELAY_MS)
  }

  // antd calls this only for edits made in the form. Setting values from code
  // (`undo`, `loadSavedCopy`) does not call it, so those keep the history in
  // step themselves - there is nothing to skip.
  const onValuesChange = (_changed, allValues) => {
    undoStackRef.current = [
      ...undoStackRef.current.slice(-(UNDO_LIMIT - 1)),
      previousValuesRef.current,
    ]
    setUndoCount(undoStackRef.current.length)
    previousValuesRef.current = allValues
    setDirty(true)
    scheduleAutosave()
  }

  const undo = () => {
    const stack = undoStackRef.current
    if (stack.length === 0) return
    const previous = stack[stack.length - 1]
    undoStackRef.current = stack.slice(0, -1)
    setUndoCount(undoStackRef.current.length)
    previousValuesRef.current = previous
    form.setFieldsValue(previous)
    setDirty(true)
    scheduleAutosave()
  }

  // Leaving the page (route change or unmount) flushes any edit still
  // waiting on the debounce, so nothing typed is lost.
  useEffect(
    () => () => {
      if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current)
      if (dirtyRef.current && !conflictRef.current) {
        saveCv.mutate({
          id: cv.id,
          version: savedRef.current.version,
          data: toCvData(form.getFieldsValue(true), savedRef.current.data),
        })
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only on unmount; refs carry the latest values.
    [],
  )

  /** The other copy wins: load it into the form. */
  const loadSavedCopy = () => {
    const values = toFormValues(conflict.data)
    form.setFieldsValue(values)
    previousValuesRef.current = values
    setSaved(conflict)
    setConflict(null)
    setDirty(false)
    // The undo stack is for this edit's history; a different saved copy
    // starts a fresh one.
    undoStackRef.current = []
    setUndoCount(0)
    message.info('Loaded the saved copy.')
  }

  const changeTemplate = (template) =>
    updateCv.mutate(
      { id: cv.id, template },
      {
        // Only the template changes: keep this form's version and content.
        onSuccess: (next) => setSaved((current) => ({ ...current, template: next.template })),
        onError: (error) =>
          message.error(getApiErrorMessage(error, 'Could not change the template.')),
      },
    )

  return (
    <ConfigProvider theme={wizardTheme}>
      <CvEditorContext.Provider value={{ cvId: cv.id, applyValue, ensureSaved }}>
        <Form
          form={form}
          layout="vertical"
          requiredMark={false}
          initialValues={toFormValues(cv.data)}
          onValuesChange={onValuesChange}
          className={styles.form}
        >
          <div className={styles.heading}>
            <div className={styles.titleBlock}>
              <Link to="/cvs" className={styles.back}>
                <Icon src={arrowLeftIcon} size={14} /> My CVs
              </Link>
              <h1 className={styles.title}>{cv.name}</h1>
            </div>
            <div className={styles.actions}>
              <Select
                aria-label="Template"
                className={styles.template}
                value={saved.template}
                options={CV_TEMPLATES.map(({ value, label }) => ({ value, label }))}
                onChange={changeTemplate}
                loading={updateCv.isPending}
                suffixIcon={<Icon src={chevronDownIcon} className={styles.fieldIcon} />}
              />
              <Button onClick={undo} disabled={undoCount === 0}>
                Undo
              </Button>
              <span className={styles.saveStatus} role="status">
                {saveCv.isPending ? 'Saving…' : dirty ? 'Unsaved changes' : 'Saved'}
              </span>
              <Button onClick={downloadCurrentPdf} loading={downloadPdf.isPending}>
                Download PDF
              </Button>
              <Button type="primary" onClick={save} loading={saveCv.isPending}>
                Save
              </Button>
            </div>
          </div>

          <Segmented
            className={styles.paneSwitch}
            aria-label="Show"
            value={pane}
            onChange={setPane}
            options={[
              { value: 'edit', label: 'Edit' },
              { value: 'preview', label: 'Preview' },
            ]}
          />

          <div className={styles.workspace}>
            <div className={styles.editPane} data-active={pane === 'edit'}>
              <Section title="ATS report">
                <AtsReport cvId={cv.id} version={saved.version} template={saved.template} />
              </Section>

              <AiSection />

              <Section title="About you">
                <Row gutter={12}>
                  <Col xs={24} sm={12}>
                    <Form.Item name={['basics', 'full_name']} label="Full name">
                      <Input maxLength={CV_LIMITS.fullName} />
                    </Form.Item>
                  </Col>
                  <Col xs={24} sm={12}>
                    <Form.Item name={['basics', 'headline']} label="Headline">
                      <Input maxLength={CV_LIMITS.headline} placeholder="e.g. Backend developer" />
                    </Form.Item>
                  </Col>
                </Row>
                <Row gutter={12}>
                  <Col xs={24} sm={8}>
                    <Form.Item name={['basics', 'city']} label="City">
                      <Input maxLength={CV_LIMITS.city} />
                    </Form.Item>
                  </Col>
                  <Col xs={24} sm={8}>
                    <Form.Item
                      name={['basics', 'email']}
                      label="Email"
                      rules={[{ type: 'email', message: 'Enter a valid email' }]}
                    >
                      <Input maxLength={CV_LIMITS.email} />
                    </Form.Item>
                  </Col>
                  <Col xs={24} sm={8}>
                    <Form.Item name={['basics', 'phone']} label="Phone">
                      <Input maxLength={CV_LIMITS.phone} />
                    </Form.Item>
                  </Col>
                </Row>
                <span className={styles.subLabel}>Links</span>
                <LinksList />
              </Section>

              <Section title="Summary">
                <SummaryField />
              </Section>

              {['experience', 'education'].map((section) => (
                <Section
                  key={section}
                  title={
                    <SectionTitle
                      title={ENTRY_SECTIONS[section].title}
                      name={section}
                      max={CV_LIMITS.entries}
                    />
                  }
                >
                  <EntryList section={section} marks={saved.marks?.[section]} />
                </Section>
              ))}

              <Section title="Skills">
                <Form.Item
                  name="skills"
                  extra={`Up to ${CV_LIMITS.skills}. Pick a suggestion, or press Enter to add what you typed.`}
                  rules={[
                    {
                      validator: (_rule, skills = []) =>
                        skills.length > CV_LIMITS.skills
                          ? Promise.reject(new Error(`At most ${CV_LIMITS.skills} skills`))
                          : skills.some((skill) => skill.trim().length > CV_LIMITS.skill)
                            ? Promise.reject(
                                new Error(`A skill can be at most ${CV_LIMITS.skill} characters`),
                              )
                            : Promise.resolve(),
                    },
                  ]}
                >
                  <SkillsSelect aria-label="Skills" placeholder="e.g. Python, React" />
                </Form.Item>
              </Section>

              {['projects', 'certifications'].map((section) => (
                <Section
                  key={section}
                  title={
                    <SectionTitle
                      title={ENTRY_SECTIONS[section].title}
                      name={section}
                      max={CV_LIMITS.entries}
                    />
                  }
                >
                  <EntryList section={section} />
                </Section>
              ))}

              <Section
                title={
                  <SectionTitle title="Languages" name="languages" max={CV_LIMITS.languages} />
                }
              >
                <LanguagesList />
              </Section>

              <Section
                title={<SectionTitle title="Other sections" name="custom" max={CV_LIMITS.custom} />}
              >
                <CustomSections />
              </Section>
              <Section title="Tailor for a job">
                <p className={styles.hint}>
                  Pick an open job to see how well this CV fits it, and get suggestions to bring it
                  closer. Nothing changes until you use one.
                </p>
                <TailorPanel />
              </Section>

              <Section title="Recommendations">
                <p className={styles.hint}>
                  Show up to 5 of the recommendations you received. Only ones that stay submitted
                  are printed.
                </p>
                <Form.Item name="recommendations" noStyle>
                  <RecommendationPicker />
                </Form.Item>
              </Section>

              <Section title="Sections">
                <p className={styles.hint}>
                  Move a section up or down, or hide it. This also sets the order of the PDF.
                </p>
                <Form.Item name="layout" noStyle>
                  <SectionsPanel />
                </Form.Item>
              </Section>
            </div>

            <div className={styles.previewPane} data-active={pane === 'preview'}>
              <LivePreview form={form} initial={cv.data} saved={saved} />
            </div>
          </div>
        </Form>
      </CvEditorContext.Provider>

      <Modal
        open={Boolean(conflict)}
        title="This CV was changed somewhere else"
        onCancel={() => setConflict(null)}
        footer={[
          <Button key="saved" onClick={loadSavedCopy}>
            Use the saved copy
          </Button>,
          <Button
            key="mine"
            type="primary"
            loading={saveCv.isPending}
            onClick={() => send(conflict, conflict.version)}
          >
            Keep mine
          </Button>,
        ]}
      >
        <p className={styles.dialogText}>
          It was saved in another tab or window after you opened it. Keep your changes, or load the
          saved copy and lose them.
        </p>
      </Modal>
    </ConfigProvider>
  )
}

/** `/cvs/:cvId` - loads the CV, then shows its form (#172). */
function CvEditorPage() {
  const { cvId } = useParams()
  const { data: cv, isPending, isError, error, refetch } = useCv(cvId)

  if (isPending) {
    return (
      <Flex justify="center" className={styles.loading}>
        <Spin size="large" />
      </Flex>
    )
  }

  if (isError) {
    const notFound = error?.response?.status === 404
    return (
      <div className={styles.page}>
        <Alert
          type="error"
          showIcon
          title={notFound ? 'Couldn’t find that CV.' : 'Could not load this CV.'}
          action={
            notFound ? (
              <Link to="/cvs">Back to my CVs</Link>
            ) : (
              <Button onClick={() => refetch()}>Retry</Button>
            )
          }
        />
      </div>
    )
  }

  return (
    <div className={styles.page}>
      {/* key: another CV starts a fresh form, never the last one's text. */}
      <CvForm key={cv.id} cv={cv} />
    </div>
  )
}

export default CvEditorPage
