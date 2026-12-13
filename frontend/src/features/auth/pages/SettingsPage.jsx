import { useState } from 'react'

import { App, Button, Card, Divider, Flex, Form, Input, Modal, Typography } from 'antd'

import { getApiErrorMessage } from '@/shared/api/getApiErrorMessage'
import { saveBlob } from '@/shared/lib/saveBlob'

import {
  useChangePassword,
  useDeleteMyAccount,
  useExportMyData,
  useLogoutEverywhere,
} from '../hooks/useAuth'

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

/** "Download my data" (#225): one JSON file with everything Patron holds. */
function DownloadMyData() {
  const { message } = App.useApp()
  const { mutate, isPending } = useExportMyData()

  const onClick = () => {
    mutate(undefined, {
      onSuccess: ({ blob, filename }) => saveBlob(blob, filename),
      onError: (error) =>
        message.error(getApiErrorMessage(error, 'Could not download your data. Please try again.')),
    })
  }

  return (
    <>
      <Title level={5}>Download my data</Title>
      <Paragraph type="secondary">
        Your profile, CVs, and the recommendations and referrals you wrote or received, as one file.
      </Paragraph>
      <Button loading={isPending} onClick={onClick}>
        Download my data
      </Button>
    </>
  )
}

/** Asks for the password again (or, with no password, the account's own email). */
function DeleteAccountModal({ open, onClose }) {
  const { message } = App.useApp()
  const [form] = Form.useForm()
  const deleteAccount = useDeleteMyAccount()

  const onFinish = ({ confirm }) => {
    deleteAccount.mutate(
      { password: confirm, email: confirm },
      {
        onError: (error) => {
          message.error(
            getApiErrorMessage(error, 'Could not delete your account. Please try again.'),
          )
          form.resetFields()
        },
      },
    )
  }

  return (
    <Modal
      open={open}
      title="Delete your account?"
      onCancel={onClose}
      footer={null}
      destroyOnHidden
    >
      <Paragraph>
        This is permanent. Your profile, CV, photo and verification documents are deleted, and every
        recommendation or referral you wrote or received goes with it. If you own a company, the
        longest-standing recruiter takes it over; with nobody left, the company and its jobs are
        deleted too.
      </Paragraph>
      <Form
        form={form}
        layout="vertical"
        onFinish={onFinish}
        disabled={deleteAccount.isPending}
        autoComplete="off"
      >
        <Form.Item
          name="confirm"
          label="Password (or your account email, if you signed up with LinkedIn)"
          rules={[{ required: true, message: 'Enter your password or email to confirm' }]}
        >
          <Input.Password placeholder="Your password" />
        </Form.Item>
        <Button danger type="primary" htmlType="submit" loading={deleteAccount.isPending} block>
          Delete my account
        </Button>
      </Form>
    </Modal>
  )
}

/** "Delete my account" (#225): a clear warning before the password-confirmed modal. */
function DeleteAccountSection() {
  const [open, setOpen] = useState(false)

  return (
    <>
      <Title level={5}>Delete my account</Title>
      <Paragraph type="secondary">
        Permanently deletes your account and everything it holds. This cannot be undone.
      </Paragraph>
      <Button danger onClick={() => setOpen(true)}>
        Delete my account
      </Button>
      <DeleteAccountModal open={open} onClose={() => setOpen(false)} />
    </>
  )
}

/**
 * @param {object} props
 * @param {import('react').ReactNode} [props.children] - settings owned by other
 *   features, which the app puts in (auth cannot import them)
 */
function SettingsPage({ children }) {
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

        {children ? (
          <>
            <Divider />
            {children}
          </>
        ) : null}

        <Divider />
        <LogOutEverywhere />

        <Divider />
        <DownloadMyData />

        <Divider />
        <DeleteAccountSection />
      </Card>
    </Flex>
  )
}

export default SettingsPage
