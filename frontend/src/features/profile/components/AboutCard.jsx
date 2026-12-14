import { UserOutlined } from '@ant-design/icons'

import styles from './AboutCard.module.css'
import { EditMenu } from './CardActions'
import ProfileCard from './ProfileCard'

/** The bio (Figma About, 14:194). */
function AboutCard({ bio, isOwn = false }) {
  return (
    <ProfileCard
      id="about"
      title="About"
      icon={<UserOutlined />}
      extra={
        isOwn ? (
          <EditMenu name="About" links={[{ to: '/profile/edit', label: 'Edit profile' }]} />
        ) : null
      }
    >
      <p className={bio ? styles.text : styles.empty}>{bio || 'No bio added yet.'}</p>
    </ProfileCard>
  )
}

export default AboutCard
