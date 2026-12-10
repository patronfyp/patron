import { App, Button, Card, Divider, Flex, Form, Input, Typography } from 'antd'

import { getApiErrorMessage } from '@/shared/api/getApiErrorMessage'

import { useChangePassword, useLogoutEverywhere } from '../hooks/useAuth'

import styles from './SettingsPage.module.css'

const { Title, Paragraph } = Typography

function ChangePasswordForm() {
  const { message } = App.useApp()
  const [form] = Form.useForm()
  const { mutate, isPending } = useChangePassword()

  const onFinish = (values) => {
    mutate(
      { currentPassword: values.currentPassword, newPassword: values.newPassword },
      {
        onSuccess: () => {
          message.success('Your password has been changed.')
          form.resetFields()
        },
        // The backend's message already says what went wrong.
        onError: (error) =>
          message.error(
            getApiErrorMessage(error, 'Could not change your password. Please try again.'),
          ),
      },
    )
  }

  return (
    <Form form={form} layout="vertical" onFinish={onFinish} disabled={isPending} autoComplete="off">
      <Form.Item
        name="currentPassword"
        label="Current password"
        rules={[{ required: true, message: 'Enter your current password' }]}
      >
        <Input.Password placeholder="Your current password" />
      </Form.Item>

      <Form.Item
        name="newPassword"
        label="New password"
        rules={[
          { required: true, message: 'Password is required' },
          { min: 8, message: 'At least 8 characters' },
        ]}
      >
        <Input.Password placeholder="At least 8 characters" />
      </Form.Item>

      <Form.Item
        name="confirmPassword"
        label="Confirm new password"
        dependencies={['newPassword']}
        rules={[
          { required: true, message: 'Please confirm your new password' },
          ({ getFieldValue }) => ({
            validator(_rule, value) {
              if (!value || getFieldValue('newPassword') === value) {
                return Promise.resolve()
              }
              return Promise.reject(new Error('Passwords do not match'))
            },
          }),
        ]}
      >
        <Input.Password placeholder="Re-enter your new password" />
      </Form.Item>

      <Button type="primary" htmlType="submit" loading={isPending} block>
        Change password
      </Button>
    </Form>
  )
}

// Ends every sign-in of the account (ADR 0034), for a lost phone or a shared computer.
function LogOutEverywhere() {
  const { message } = App.useApp()
  const { mutate, isPending } = useLogoutEverywhere()

  const onClick = () => {
    mutate(undefined, {
      onError: (error) =>
        message.error(getApiErrorMessage(error, 'Could not sign you out. Please try again.')),
    })
  }

  return (
    <>
      <Title level={5}>Sign out everywhere</Title>
      <Paragraph type="secondary">
        Ends your sign-in on every device, including this one. Anyone using your account on another
        device has to sign in again.
      </Paragraph>
      <Button danger loading={isPending} onClick={onClick}>
        Log out everywhere
      </Button>
    </>
  )
}

function SettingsPage() {
  return (
    <Flex justify="center" className={styles.page}>
      <Card className={styles.card}>
        <Title level={3} className={styles.title}>
          Account settings
        </Title>
        <Paragraph type="secondary" className={styles.subtitle}>
          Change the password you sign in with, or sign out of every device.
        </Paragraph>

        <ChangePasswordForm />

        <Divider />
        <LogOutEverywhere />
      </Card>
    </Flex>
  )
}

export default SettingsPage
