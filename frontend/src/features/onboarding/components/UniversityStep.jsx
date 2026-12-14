import { Form, Select } from 'antd'

import capIcon from '@/assets/icons/cap-16.svg'
import chevronDownIcon from '@/assets/icons/chevron-down.svg'
import fileIcon from '@/assets/icons/file-18.svg'
import mailIcon from '@/assets/icons/mail-18.svg'
import Icon from '@/shared/components/Icon/Icon'

import DegreeFields from './DegreeFields'
import DocumentUpload from './DocumentUpload'
import EmailCodeVerification from './EmailCodeVerification'
import OptionCards from './OptionCards'
import styles from './UniversityStep.module.css'

// Until there's a university API. Names and domains must match
// UNIVERSITY_DOMAINS in the backend's verification/service.py.
const UNIVERSITIES = [
  { name: 'Lahore University of Management Sciences (LUMS)', domain: 'lums.edu.pk' },
  { name: 'National University of Sciences and Technology (NUST)', domain: 'nust.edu.pk' },
  {
    name: 'FAST National University of Computer and Emerging Sciences (FAST-NUCES)',
    domain: 'nu.edu.pk',
  },
  { name: 'COMSATS University Islamabad', domain: 'comsats.edu.pk' },
  { name: 'University of Engineering and Technology (UET) Lahore', domain: 'uet.edu.pk' },
  { name: 'Information Technology University (ITU)', domain: 'itu.edu.pk' },
  { name: 'Ghulam Ishaq Khan Institute (GIKI)' },
  { name: 'Institute of Business Administration (IBA) Karachi' },
  { name: 'University of the Punjab' },
  { name: 'Quaid-i-Azam University' },
  { name: 'Habib University' },
  { name: 'Aga Khan University' },
  { name: 'NED University of Engineering and Technology' },
]

const UNIVERSITY_OPTIONS = UNIVERSITIES.map(({ name }) => ({ value: name, label: name }))

/**
 * Step 3 - university, degree, year and how to verify it (Figma 9:203).
 *
 * @param {object} props
 * @param {string} [props.defaultEmail] - the sign-up email, if the user chose
 *   to reuse it on the Account step
 * @param {string | null} [props.verifiedEmail] - a university email already verified
 * @param {boolean} [props.hasPendingDocument] - a registrar record is already uploaded
 */
function UniversityStep({ defaultEmail, verifiedEmail, hasPendingDocument }) {
  const university = Form.useWatch('university')
  const verificationMethod = Form.useWatch('verification_method')
  const domain = UNIVERSITIES.find((item) => item.name === university)?.domain

  const methods = [
    {
      value: 'university_email',
      title: 'University email',
      badge: 'Fastest',
      description: domain
        ? `We send a code to your @${domain} address.`
        : "Your university can't be verified by email yet - use the registrar record.",
      icon: mailIcon,
    },
    {
      value: 'registrar_record',
      title: 'Registrar record',
      description: 'Upload your transcript or degree. Reviewed within 24 hours.',
      icon: fileIcon,
    },
  ]

  return (
    <div className={styles.fields}>
      <Form.Item
        name="university"
        label="University"
        rules={[{ required: true, message: 'Select your university' }]}
      >
        <Select
          showSearch
          placeholder="Search for your university"
          options={UNIVERSITY_OPTIONS}
          prefix={<Icon src={capIcon} className={styles.fieldIcon} />}
          suffixIcon={<Icon src={chevronDownIcon} className={styles.fieldIcon} />}
        />
      </Form.Item>

      <DegreeFields />

      <Form.Item
        name="verification_method"
        label="Verification method"
        initialValue={hasPendingDocument ? 'registrar_record' : 'university_email'}
      >
        <OptionCards name="verification_method" options={methods} />
      </Form.Item>

      {verificationMethod === 'university_email' && domain ? (
        <EmailCodeVerification
          kind="university"
          label="University email"
          placeholder={`you@${domain}`}
          helpText="Use the email address your university issued you."
          defaultEmail={defaultEmail?.endsWith(domain) ? defaultEmail : ''}
          verifiedEmail={verifiedEmail}
        />
      ) : null}

      {verificationMethod === 'registrar_record' ? (
        <DocumentUpload
          kind="university"
          buttonLabel="Upload transcript or degree"
          inputLabel="Transcript or degree"
          hasPendingDocument={hasPendingDocument}
        />
      ) : null}
    </div>
  )
}

export default UniversityStep
