import { useState } from 'react'

import { TagOutlined } from '@ant-design/icons'
import { Link } from 'react-router-dom'

import { EditMenu, ViewAll } from './CardActions'
import ProfileCard from './ProfileCard'
import ProfileChip from './ProfileChip'
import styles from './SkillsCard.module.css'

const SHOWN = 8

/** Figma Skills (14:338). Each skill opens the jobs that ask for it. */
function SkillsCard({ skills, isOwn = false }) {
  const [all, setAll] = useState(false)
  const visible = all ? skills : skills.slice(0, SHOWN)

  return (
    <ProfileCard
      id="skills"
      title="Skills"
      icon={<TagOutlined />}
      extra={
        <>
          {skills.length > SHOWN ? <ViewAll open={all} onToggle={() => setAll(!all)} /> : null}
          {isOwn ? (
            <EditMenu
              name="Skills"
              links={[{ to: '/profile/edit#edit-skills', label: 'Edit skills' }]}
            />
          ) : null}
        </>
      }
    >
      {skills.length ? (
        <ul className={styles.chips}>
          {visible.map((skill) => (
            <li key={skill}>
              <Link
                to={`/jobs?skills=${encodeURIComponent(skill)}`}
                className={styles.chipLink}
                title={`Jobs asking for ${skill}`}
              >
                <ProfileChip tone="neutral" large>
                  {skill}
                </ProfileChip>
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <p className={styles.empty}>No skills added yet.</p>
      )}
    </ProfileCard>
  )
}

export default SkillsCard
