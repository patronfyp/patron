import { App, Button, Dropdown } from 'antd'
import { useNavigate } from 'react-router-dom'

import dotsIcon from '@/assets/icons/dots-18.svg'
import { getApiErrorMessage } from '@/shared/api/getApiErrorMessage'
import Icon from '@/shared/components/Icon/Icon'

import { useDeleteCv, useDownloadCvPdf, useDuplicateCv, useUpdateCv } from '../hooks/useCvs'

/**
 * The "⋯" menu on a CV in the list (#173): rename opens a modal, everything
 * else happens from here. Duplicate is hidden once the cap is reached - a
 * new copy would just be refused.
 *
 * @param {object} props
 * @param {import('../api/cv.api').CvSummary} props.cv
 * @param {boolean} props.full
 * @param {() => void} props.onRename
 */
function CvRowActions({ cv, full, onRename }) {
  const { modal, message } = App.useApp()
  const navigate = useNavigate()
  const updateCv = useUpdateCv()
  const duplicateCv = useDuplicateCv()
  const deleteCv = useDeleteCv()
  const downloadPdf = useDownloadCvPdf()

  const fail = (fallback) => (error) => message.error(getApiErrorMessage(error, fallback))

  const setDefault = () =>
    updateCv.mutate(
      { id: cv.id, is_default: true },
      { onError: fail('Could not set this as your default. Please try again.') },
    )

  const duplicate = () =>
    duplicateCv.mutate(cv.id, {
      onSuccess: (copy) => navigate(`/cvs/${copy.id}`),
      onError: fail('Could not duplicate this CV. Please try again.'),
    })

  const download = () => {
    message.loading({ key: `pdf-${cv.id}`, content: 'Making the PDF…' })
    downloadPdf.mutate(cv.id, {
      onSuccess: () => message.destroy(`pdf-${cv.id}`),
      onError: (error) =>
        message.error({
          key: `pdf-${cv.id}`,
          content: getApiErrorMessage(error, 'Could not make the PDF. Please try again.'),
        }),
    })
  }

  const confirmDelete = () =>
    modal.confirm({
      title: `Delete “${cv.name}”?`,
      content: 'This CV is deleted for good.',
      okText: 'Delete',
      okButtonProps: { danger: true },
      onOk: () =>
        deleteCv
          .mutateAsync(cv.id)
          .then(() => message.success(`“${cv.name}” is deleted.`))
          .catch(fail('Could not delete this CV. Please try again.')),
    })

  const items = [
    { key: 'rename', label: 'Rename' },
    { key: 'pdf', label: 'Download PDF' },
    ...(full ? [] : [{ key: 'duplicate', label: 'Duplicate' }]),
    ...(cv.is_default ? [] : [{ key: 'default', label: 'Set as default' }]),
    { key: 'delete', label: 'Delete', danger: true },
  ]

  const menu = {
    items,
    onClick: ({ key }) => {
      if (key === 'rename') onRename()
      if (key === 'pdf') download()
      if (key === 'duplicate') duplicate()
      if (key === 'default') setDefault()
      if (key === 'delete') confirmDelete()
    },
  }

  return (
    <Dropdown menu={menu} trigger={['click']} placement="bottomRight">
      <Button
        type="text"
        size="small"
        aria-label={`Actions for ${cv.name}`}
        icon={<Icon src={dotsIcon} size={18} />}
      />
    </Dropdown>
  )
}

export default CvRowActions
