import { useState } from 'react'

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
  Select,
  Spin,
} from 'antd'
import { Link, useParams } from 'react-router-dom'

import arrowLeftIcon from '@/assets/icons/arrow-left.svg'
import chevronDownIcon from '@/assets/icons/chevron-down.svg'
import plusIcon from '@/assets/icons/plus-12.svg'
import trashIcon from '@/assets/icons/trash.svg'
import { wizardTheme } from '@/config/theme'
import { getApiErrorMessage } from '@/shared/api/getApiErrorMessage'
import Icon from '@/shared/components/Icon/Icon'

import BulletList from '../components/BulletList'
import EntryList from '../components/EntryList'
import { useCv, useSaveCv, useUpdateCv } from '../hooks/useCvs'
import { fieldErrorsFrom, toCvData, toFormValues } from '../lib/cvForm'
import { CV_LIMITS, CV_TEMPLATES, ENTRY_SECTIONS } from '../lib/cvLimits'

import styles from './CvEditorPage.module.css'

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
              <BulletList name={[field.name, 'bullets']} label="Points" />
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

/**
 * The CV's form. Saving sends the whole content with the version it started
 * from; if the CV was saved somewhere else meanwhile (a 409), the user picks
 * which copy to keep (ADR 0030 decision 5).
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

  const send = (base, version) =>
    saveCv.mutate(
      { id: cv.id, version, data: toCvData(form.getFieldsValue(true), base.data) },
      {
        onSuccess: (next) => {
          setSaved(next)
          setConflict(null)
          message.success('CV saved.')
        },
        onError: (error) => {
          if (error?.response?.data?.code === 'cv_version_conflict') {
            setConflict(error.response.data.current)
            return
          }
          form.setFields(fieldErrorsFrom(error))
          message.error(getApiErrorMessage(error, 'Could not save this CV. Please try again.'))
        },
      },
    )

  const save = async () => {
    try {
      await form.validateFields()
    } catch {
      return
    }
    send(saved, saved.version)
  }

  /** The other copy wins: load it into the form. */
  const loadSavedCopy = () => {
    form.setFieldsValue(toFormValues(conflict.data))
    setSaved(conflict)
    setConflict(null)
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
      <Form
        form={form}
        layout="vertical"
        requiredMark={false}
        initialValues={toFormValues(cv.data)}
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
            <Button type="primary" onClick={save} loading={saveCv.isPending}>
              Save
            </Button>
          </div>
        </div>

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
          <Form.Item name="summary" label="A few lines about you" className={styles.last}>
            <Input.TextArea
              autoSize={{ minRows: 3, maxRows: 8 }}
              maxLength={CV_LIMITS.summary}
              showCount
              placeholder="What you do, what you're good at, and what you're looking for."
            />
          </Form.Item>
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
            extra={`Up to ${CV_LIMITS.skills}. Press Enter after each.`}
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
            <Select
              mode="tags"
              aria-label="Skills"
              placeholder="e.g. Python, React"
              open={false}
            />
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
          title={<SectionTitle title="Languages" name="languages" max={CV_LIMITS.languages} />}
        >
          <LanguagesList />
        </Section>

        <Section
          title={<SectionTitle title="Other sections" name="custom" max={CV_LIMITS.custom} />}
        >
          <CustomSections />
        </Section>
      </Form>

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
