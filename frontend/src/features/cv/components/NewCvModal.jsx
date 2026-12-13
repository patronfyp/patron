import { App, Form, Input, Modal, Radio } from 'antd'
import { useNavigate } from 'react-router-dom'

import { getApiErrorMessage } from '@/shared/api/getApiErrorMessage'

import { useCreateCv } from '../hooks/useCvs'
import { CV_LIMITS, CV_TEMPLATES } from '../lib/cvLimits'

import styles from './NewCvModal.module.css'

/** A small sketch of each template's look: the heading and two sections. */
function TemplateSketch({ template }) {
  return (
    <span className={`${styles.sketch} ${styles[template]}`} aria-hidden="true">
      <span className={styles.sketchName} />
      <span className={styles.sketchLine} />
      <span className={styles.sketchHeading} />
      <span className={styles.sketchLine} />
      <span className={styles.sketchLine} />
      <span className={styles.sketchHeading} />
      <span className={styles.sketchLine} />
    </span>
  )
}

/**
 * Start a CV: its name, its template (the gallery) and whether to start from
 * the profile. Opens the editor once it is made.
 *
 * @param {{ open: boolean, onClose: () => void }} props
 */
function NewCvModal({ open, onClose }) {
  const { message } = App.useApp()
  const navigate = useNavigate()
  const [form] = Form.useForm()
  const createCv = useCreateCv()

  const create = async () => {
    let values
    try {
      values = await form.validateFields()
    } catch {
      return
    }
    // "With AI" starts from the profile too, then opens the editor at the AI panel.
    const { start, ...rest } = values
    createCv.mutate(
      { ...rest, name: values.name.trim(), prefill: start !== 'blank' },
      {
        onSuccess: (cv) => {
          onClose()
          navigate(start === 'ai' ? `/cvs/${cv.id}?ai=1` : `/cvs/${cv.id}`)
        },
        onError: (error) =>
          message.error(getApiErrorMessage(error, 'Could not create this CV. Please try again.')),
      },
    )
  }

  return (
    <Modal
      open={open}
      title="New CV"
      okText="Create CV"
      onOk={create}
      onCancel={onClose}
      confirmLoading={createCv.isPending}
      destroyOnHidden
      width={620}
    >
      <Form
        form={form}
        layout="vertical"
        requiredMark={false}
        preserve={false}
        initialValues={{ name: '', template: 'classic', start: 'profile' }}
      >
        <Form.Item
          name="name"
          label="Name"
          extra="Only you see this, e.g. “Backend roles”."
          rules={[{ required: true, whitespace: true, message: 'Give this CV a name' }]}
        >
          <Input maxLength={CV_LIMITS.name} />
        </Form.Item>

        <Form.Item name="template" label="Template">
          <Radio.Group className={styles.templates}>
            {CV_TEMPLATES.map((template) => (
              <Radio.Button key={template.value} value={template.value} className={styles.template}>
                <TemplateSketch template={template.value} />
                <span className={styles.templateName}>{template.label}</span>
                <span className={styles.templateText}>{template.description}</span>
              </Radio.Button>
            ))}
          </Radio.Group>
        </Form.Item>

        <Form.Item name="start" label="Start from">
          <Radio.Group
            options={[
              { value: 'profile', label: 'My profile (education, work, skills)' },
              { value: 'ai', label: 'My profile, then write it with AI' },
              { value: 'blank', label: 'A blank page' },
            ]}
          />
        </Form.Item>
      </Form>
    </Modal>
  )
}

export default NewCvModal
