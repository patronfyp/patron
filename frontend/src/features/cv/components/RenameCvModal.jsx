import { App, Form, Input, Modal } from 'antd'

import { getApiErrorMessage } from '@/shared/api/getApiErrorMessage'

import { useUpdateCv } from '../hooks/useCvs'
import { CV_LIMITS } from '../lib/cvLimits'

/**
 * Rename a CV (#173). Only the name changes; its content and version stay.
 *
 * @param {{ cv: import('../api/cv.api').CvSummary | null, onClose: () => void }} props
 */
function RenameCvModal({ cv, onClose }) {
  const { message } = App.useApp()
  const [form] = Form.useForm()
  const updateCv = useUpdateCv()

  const rename = async () => {
    let values
    try {
      values = await form.validateFields()
    } catch {
      return
    }
    updateCv.mutate(
      { id: cv.id, name: values.name.trim() },
      {
        onSuccess: onClose,
        onError: (error) =>
          message.error(getApiErrorMessage(error, 'Could not rename this CV. Please try again.')),
      },
    )
  }

  return (
    <Modal
      open={Boolean(cv)}
      title="Rename CV"
      okText="Save"
      onOk={rename}
      onCancel={onClose}
      confirmLoading={updateCv.isPending}
      destroyOnHidden
    >
      <Form
        form={form}
        layout="vertical"
        requiredMark={false}
        preserve={false}
        initialValues={{ name: cv?.name ?? '' }}
      >
        <Form.Item
          name="name"
          label="Name"
          rules={[{ required: true, whitespace: true, message: 'Give this CV a name' }]}
        >
          <Input maxLength={CV_LIMITS.name} />
        </Form.Item>
      </Form>
    </Modal>
  )
}

export default RenameCvModal
