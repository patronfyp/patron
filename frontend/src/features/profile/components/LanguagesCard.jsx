import { GlobalOutlined } from '@ant-design/icons'

import { AddPrompt, EditMenu } from './CardActions'
import styles from './Portfolio.module.css'
import ProfileCard from './ProfileCard'
import ProfileChip from './ProfileChip'

function LanguagesCard({ languages, isOwn = false }) {
  if (!languages.length && !isOwn) return null

  return (
    <ProfileCard
      id="languages"
      title="Languages"
      icon={<GlobalOutlined />}
      extra={
        isOwn ? (
          <EditMenu name="Languages" links={[{ to: '/cvs', label: 'Edit in CV Builder' }]} />
        ) : null
      }
    >
      {languages.length ? (
        <div className={styles.tags}>
          {languages.map((language) => (
            <ProfileChip key={language.name} tone="neutral" large>
              {[language.name, language.level].filter(Boolean).join(' · ')}
            </ProfileChip>
          ))}
        </div>
      ) : (
        <AddPrompt>No languages yet.</AddPrompt>
      )}
    </ProfileCard>
  )
}

export default LanguagesCard
