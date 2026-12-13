import { TeamOutlined } from '@ant-design/icons'
import { App, Switch } from 'antd'

import { getApiErrorMessage } from '@/shared/api/getApiErrorMessage'

import { useProfileTrust, useShowOnProfile } from '../hooks/usePublicProfile'

import ProfileCard from './ProfileCard'
import styles from './Trust.module.css'

/**
 * The recommendations behind a profile (#261). Others see the ones the person
 * turned on; on your own you see every submitted one, with its switch.
 */
function ProfileRecommendations({ userId, isOwn }) {
  const { message } = App.useApp()
  const { data } = useProfileTrust(userId)
  const show = useShowOnProfile(userId)

  if (!data?.shown?.length) return null

  const toggle = (id, next) =>
    show.mutate(
      { id, show: next },
      {
        onError: (error) =>
          message.error(getApiErrorMessage(error, 'Could not change that. Please try again.')),
      },
    )

  return (
    <ProfileCard id="recommendations" title="Recommendations" icon={<TeamOutlined />}>
      {isOwn ? (
        <p className={styles.hint}>
          Only the ones you turn on are visible to others. The rest stay private.
        </p>
      ) : null}
      <ul className={styles.list}>
        {data.shown.map((item) => (
          <li key={item.id} className={styles.item}>
            <p className={styles.quote}>“{item.recommendation}”</p>
            <p className={styles.by}>
              {item.recommender.full_name} · for {item.job_title} at {item.company_name}
            </p>
            {isOwn ? (
              <label className={styles.switch}>
                <Switch
                  size="small"
                  checked={item.shown}
                  loading={show.isPending && show.variables?.id === item.id}
                  onChange={(next) => toggle(item.id, next)}
                  aria-label={`Show ${item.recommender.full_name}'s recommendation on my profile`}
                />
                <span>{item.shown ? 'Shown on your profile' : 'Hidden'}</span>
              </label>
            ) : null}
          </li>
        ))}
      </ul>
    </ProfileCard>
  )
}

export default ProfileRecommendations
