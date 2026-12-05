import { useState } from 'react'

import { App, Button, Card, Flex, Typography } from 'antd'
import { useNavigate } from 'react-router-dom'

import RoleCards from '../components/RoleCards'
import { useSetRole } from '../hooks/useAuth'
import { forgetPickedRole, getRememberedRole } from '../lib/roleMemory'

import styles from './SelectRolePage.module.css'

const { Title, Paragraph } = Typography

// A LinkedIn sign-up has no role yet; it picks one here before the app.
function SelectRolePage() {
  const { message } = App.useApp()
  const navigate = useNavigate()
  // Pre-selects the role picked on Create account, if any.
  const [role, setRole] = useState(() => getRememberedRole())
  const { mutate, isPending } = useSetRole()

  const handleContinue = () => {
    mutate(role, {
      onSuccess: () => {
        forgetPickedRole()
        navigate('/start', { replace: true })
      },
      onError: () => message.error('Could not save your role. Please try again.'),
    })
  }

  return (
    <Flex vertical align="center" justify="center" className={styles.page}>
      <Card className={styles.card}>
        <Title level={3} className={styles.title}>
          One more thing
        </Title>
        <Paragraph type="secondary" className={styles.subtitle}>
          How will you be using Patron? You can add more roles later.
        </Paragraph>

        <RoleCards value={role} onChange={setRole} disabled={isPending} />

        <Button
          type="primary"
          block
          size="large"
          className={styles.continue}
          disabled={!role}
          loading={isPending}
          onClick={handleContinue}
        >
          Continue
        </Button>
      </Card>
    </Flex>
  )
}

export default SelectRolePage
