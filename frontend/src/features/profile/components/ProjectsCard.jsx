import { useState } from 'react'

import { CodeOutlined } from '@ant-design/icons'

import { period } from '../lib/portfolio'

import { AddPrompt, EditMenu, ViewAll } from './CardActions'
import styles from './Portfolio.module.css'
import ProfileCard from './ProfileCard'
import ProfileChip from './ProfileChip'

const SHOWN = 2

/** Projects from the CV. "Python, FastAPI" in its second field reads as tags. */
function ProjectsCard({ projects, isOwn = false }) {
  const [all, setAll] = useState(false)
  if (!projects.length && !isOwn) return null

  const visible = all ? projects : projects.slice(0, SHOWN)

  return (
    <ProfileCard
      id="projects"
      title="Projects"
      icon={<CodeOutlined />}
      extra={
        <>
          {projects.length > SHOWN ? <ViewAll open={all} onToggle={() => setAll(!all)} /> : null}
          {isOwn ? (
            <EditMenu name="Projects" links={[{ to: '/cvs', label: 'Edit in CV Builder' }]} />
          ) : null}
        </>
      }
    >
      {projects.length ? (
        <ul className={styles.items}>
          {visible.map((project) => {
            const tags = project.organisation.includes(',')
              ? project.organisation.split(',').map((tag) => tag.trim())
              : []
            return (
              <li key={`${project.title}-${project.organisation}`} className={styles.item}>
                <span className={styles.thumb} aria-hidden="true">
                  <CodeOutlined />
                </span>
                <div className={styles.body}>
                  <h3 className={styles.name}>{project.title || project.organisation}</h3>
                  <p className={styles.sub}>
                    {[tags.length ? '' : project.organisation, period(project)]
                      .filter(Boolean)
                      .join(' · ')}
                  </p>
                  {project.bullets.length ? (
                    <p className={styles.sub}>{project.bullets.join(' · ')}</p>
                  ) : null}
                  {tags.length ? (
                    <div className={styles.tags}>
                      {tags.filter(Boolean).map((tag) => (
                        <ProfileChip key={tag} tone="neutral">
                          {tag}
                        </ProfileChip>
                      ))}
                    </div>
                  ) : null}
                </div>
              </li>
            )
          })}
        </ul>
      ) : (
        <AddPrompt>No projects yet.</AddPrompt>
      )}
    </ProfileCard>
  )
}

export default ProjectsCard
