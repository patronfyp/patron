import { StarOutlined } from '@ant-design/icons'

import { AddPrompt, EditMenu } from './CardActions'
import styles from './Portfolio.module.css'
import ProfileCard from './ProfileCard'

/** The CV's own sections: achievements, awards, activities. */
function AchievementsCard({ sections, isOwn = false }) {
  if (!sections.length && !isOwn) return null

  return (
    <ProfileCard
      id="achievements"
      title="Achievements"
      icon={<StarOutlined />}
      extra={
        isOwn ? (
          <EditMenu name="Achievements" links={[{ to: '/cvs', label: 'Edit in CV Builder' }]} />
        ) : null
      }
    >
      {sections.length ? (
        sections.map((section) => (
          <div key={section.heading}>
            <h3 className={styles.name}>{section.heading}</h3>
            <ul className={styles.bullets}>
              {section.bullets.map((bullet) => (
                <li key={bullet}>{bullet}</li>
              ))}
            </ul>
          </div>
        ))
      ) : (
        <AddPrompt>No achievements yet. Add your own section, such as “Achievements”.</AddPrompt>
      )}
    </ProfileCard>
  )
}

export default AchievementsCard
