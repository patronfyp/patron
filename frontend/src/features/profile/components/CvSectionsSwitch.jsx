import { App, Switch } from 'antd'
import { Link } from 'react-router-dom'

import { useProfile, useUpdateProfile } from '@/features/onboarding'
import { getApiErrorMessage } from '@/shared/api/getApiErrorMessage'

import styles from './CvSectionsSwitch.module.css'

/** On your own profile: whether others see what your CV says. Off until you turn it on. */
function CvSectionsSwitch() {
  const { message } = App.useApp()
  const { data: profile } = useProfile()
  const update = useUpdateProfile()
  if (!profile) return null

  const toggle = (show) =>
    update.mutate(
      { show_cv_sections: show },
      {
        onSuccess: () =>
          message.success(show ? 'Others can now see these' : 'Now only you see these'),
        onError: (error) =>
          message.error(getApiErrorMessage(error, 'Could not change that. Please try again.')),
      },
    )

  return (
    <div className={styles.box}>
      <Switch
        checked={Boolean(profile.show_cv_sections)}
        loading={update.isPending}
        onChange={toggle}
        aria-label="Show my CV sections to others"
      />
      <p className={styles.text}>
        {profile.show_cv_sections
          ? 'Others see the experience, projects, certificates and languages from your CV.'
          : 'Only you see what comes from your CV. Turn on to show it to others.'}{' '}
        <Link to="/cvs">Edit your CV</Link>
      </p>
    </div>
  )
}

export default CvSectionsSwitch
