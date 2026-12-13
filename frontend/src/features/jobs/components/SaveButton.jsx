import { App, Button } from 'antd'

import bookmarkButtonIcon from '@/assets/icons/bookmark-16.svg'
import bookmarkIcon from '@/assets/icons/bookmark-18.svg'
import bookmarkFilledButtonIcon from '@/assets/icons/bookmark-filled-16.svg'
import bookmarkFilledIcon from '@/assets/icons/bookmark-filled-18.svg'
import Icon from '@/shared/components/Icon/Icon'

import { useToggleSaved } from '../hooks/useBoard'

import styles from './SaveButton.module.css'

/**
 * The bookmark (Figma icon/bookmark, 7:658). It flips at once; if the server
 * refuses, it flips back and says why.
 *
 * @param {object} props
 * @param {{ id: string, title: string, saved: boolean }} props.job
 * @param {'icon' | 'button'} [props.variant] - the card's bare icon, or Job Detail's "Save" button
 */
function SaveButton({ job, variant = 'icon' }) {
  const { message } = App.useApp()
  const toggle = useToggleSaved()

  const onClick = () =>
    toggle.mutate(
      { id: job.id, saved: !job.saved },
      {
        onError: () =>
          message.error(job.saved ? 'Could not unsave this job.' : 'Could not save this job.'),
      },
    )

  const label = job.saved ? `Unsave ${job.title}` : `Save ${job.title}`
  // Figma draws the card's bookmark at 18px (7:658) and the button's at 16px (10:1247).
  // Filled once saved: colour alone did not read as "saved".
  const icon =
    variant === 'icon' ? (
      <Icon src={job.saved ? bookmarkFilledIcon : bookmarkIcon} size={18} />
    ) : (
      <Icon src={job.saved ? bookmarkFilledButtonIcon : bookmarkButtonIcon} size={16} />
    )

  if (variant === 'button') {
    return (
      <Button
        icon={icon}
        onClick={onClick}
        aria-pressed={job.saved}
        className={job.saved ? styles.savedButton : undefined}
      >
        {job.saved ? 'Saved' : 'Save'}
      </Button>
    )
  }

  return (
    <button
      type="button"
      className={job.saved ? `${styles.bookmark} ${styles.saved}` : styles.bookmark}
      onClick={onClick}
      aria-label={label}
      aria-pressed={job.saved}
    >
      {icon}
    </button>
  )
}

export default SaveButton
