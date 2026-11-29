import { fileUrl } from '@/shared/api/fileUrl'

import styles from './CompanyLogo.module.css'

/**
 * A company's logo tile (Figma Logo/*, 44px radius 11 on a card, 7:654): the
 * uploaded logo, or the name's first letter on the inverse tile, as the
 * profile's Experience card does.
 *
 * @param {{ company: { name: string, logo_url: string | null }, size?: 'md' | 'lg' }} props
 */
function CompanyLogo({ company, size = 'md' }) {
  const src = fileUrl(company.logo_url)
  return (
    <span className={`${styles.logo} ${styles[size]}`} aria-hidden="true">
      {src ? <img className={styles.image} src={src} alt="" /> : company.name[0]?.toUpperCase()}
    </span>
  )
}

export default CompanyLogo
