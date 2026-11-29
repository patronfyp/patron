import { useMemo } from 'react'

import { Alert, Button, Flex, Spin } from 'antd'
import { useNavigate, useParams } from 'react-router-dom'

import buildingIcon from '@/assets/icons/building-14.svg'
import dotIcon from '@/assets/icons/dot-6.svg'
import pinIcon from '@/assets/icons/pin.svg'
import usersIcon from '@/assets/icons/users-14.svg'
import { COMPANY_SIZES, INDUSTRIES, usePublicCompany } from '@/features/companies'
import Icon from '@/shared/components/Icon/Icon'

import CompanyLogo from '../components/CompanyLogo'
import JobFeed from '../components/JobFeed'
import { useJobSearch } from '../hooks/useBoard'

import styles from './CompanyPage.module.css'

const label = (options, value) => options.find((option) => option.value === value)?.label

const openRoles = (total) => `${total} open ${total === 1 ? 'role' : 'roles'}`

/** The company's open jobs, from the jobs board (`GET /jobs?company_id=`). */
function OpenRoles({ company }) {
  const params = useMemo(() => ({ company_id: company.id }), [company.id])
  const query = useJobSearch(params)
  return (
    <section className={styles.roles} aria-label="Open roles">
      <h2 className={styles.rolesTitle}>Open roles</h2>
      <JobFeed
        query={query}
        emptyText={`${company.name} has no open roles right now.`}
        countText={openRoles}
      />
    </section>
  )
}

/**
 * `/companies/:companyId` - a company's public page (#133, Module 8.1): who
 * they are, then their open roles. No Figma frame; the header follows Job
 * Detail's (10:1258). Never members or emails - the API doesn't send them.
 */
function CompanyPage() {
  const { companyId } = useParams()
  const navigate = useNavigate()
  const { data: company, isPending, isError, error, refetch } = usePublicCompany(companyId)

  if (isPending) {
    return (
      <Flex justify="center" style={{ padding: 80 }}>
        <Spin size="large" />
      </Flex>
    )
  }

  if (isError) {
    return (
      <div className={styles.page}>
        {error?.response?.status === 404 ? (
          <div className={styles.gone}>
            <p className={styles.goneText}>We couldn’t find that company.</p>
            <Button type="primary" onClick={() => navigate('/jobs')}>
              Browse open jobs
            </Button>
          </div>
        ) : (
          <Alert
            type="error"
            showIcon
            title="Could not load this company."
            action={<Button onClick={() => refetch()}>Retry</Button>}
          />
        )}
      </div>
    )
  }

  const facts = [
    { icon: buildingIcon, text: label(INDUSTRIES, company.industry) },
    { icon: usersIcon, text: `${label(COMPANY_SIZES, company.size)} employees` },
    { icon: pinIcon, text: company.headquarters, size: 16 },
  ]

  return (
    <div className={styles.page}>
      <section className={styles.header}>
        <CompanyLogo company={company} size="lg" />
        <div className={styles.headline}>
          <div className={styles.titleRow}>
            <h1 className={styles.title}>{company.name}</h1>
            <span className={styles.verified}>
              <img src={dotIcon} alt="" width={6} height={6} />
              Verified company
            </span>
          </div>
          <a
            className={styles.domain}
            href={`https://${company.domain}`}
            target="_blank"
            rel="noopener noreferrer"
          >
            {company.domain}
          </a>
          <ul className={styles.facts}>
            {facts.map((fact) => (
              <li key={fact.text} className={styles.fact}>
                <Icon src={fact.icon} size={fact.size ?? 14} />
                {fact.text}
              </li>
            ))}
          </ul>
        </div>
      </section>

      <OpenRoles company={company} />
    </div>
  )
}

export default CompanyPage
