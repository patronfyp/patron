import {
  ArrowRightOutlined,
  CheckCircleFilled,
  InfoCircleOutlined,
  MinusCircleOutlined,
  SafetyCertificateOutlined,
} from '@ant-design/icons'
import { Progress, Tooltip } from 'antd'

import { useProfileTrust } from '../hooks/usePublicProfile'
import { scrollToSection, trustChecks } from '../lib/portfolio'

import ProfileCard from './ProfileCard'
import styles from './Side.module.css'

/** The share of five checkable facts that are true of this profile. */
function TrustScoreCard({ profile }) {
  const { data } = useProfileTrust(profile.user_id)
  const checks = trustChecks(profile, data)
  const score = Math.round((checks.filter((check) => check.met).length / checks.length) * 100)

  return (
    <ProfileCard
      id="trust"
      title="Trust & Credibility"
      icon={<SafetyCertificateOutlined />}
      column="side"
    >
      <div className={styles.score}>
        <Progress
          type="circle"
          size={72}
          percent={score}
          strokeColor="var(--patron-accent-primary)"
          format={(percent) => `${percent}%`}
        />
        <div>
          <h3 className={styles.scoreTitle}>
            Trust Score{' '}
            <Tooltip title="The share of the five checks below that are met.">
              <button
                type="button"
                className={styles.info}
                aria-label="How the score is worked out"
              >
                <InfoCircleOutlined />
              </button>
            </Tooltip>
          </h3>
          <p className={styles.note}>Based on what the platform can check.</p>
        </div>
      </div>
      <ul className={styles.checks}>
        {checks.map((check) => (
          <li key={check.label} className={check.met ? styles.met : styles.unmet}>
            {check.met ? (
              <CheckCircleFilled aria-label="Done" />
            ) : (
              <MinusCircleOutlined aria-label="Not yet" />
            )}
            {check.label}
          </li>
        ))}
      </ul>
      <button
        type="button"
        className={styles.details}
        onClick={() => scrollToSection(data?.shown?.length ? 'recommendations' : 'verification')}
      >
        View details <ArrowRightOutlined aria-hidden="true" />
      </button>
    </ProfileCard>
  )
}

export default TrustScoreCard
