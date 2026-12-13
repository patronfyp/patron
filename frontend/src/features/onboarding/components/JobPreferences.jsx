import { App, Button, ConfigProvider, Form, Spin, Typography } from 'antd'

import { wizardTheme } from '@/config/theme'
import { getApiErrorMessage } from '@/shared/api/getApiErrorMessage'

import { useProfile, useUpdateProfile } from '../hooks/useProfile'
import { toFormValues, toProfileChanges } from '../lib/profileForm'

import PreferencesStep from './PreferencesStep'

const { Title, Paragraph } = Typography

function PreferencesForm({ profile }) {
  const { message } = App.useApp()
  const update = useUpdateProfile()

  // Only the preference fields are on screen, so only they are sent.
  const save = (values) =>
    update.mutate(toProfileChanges(values), {
      onSuccess: () => message.success('Your job preferences are saved'),
      onError: (error) =>
        message.error(getApiErrorMessage(error, 'Could not save your preferences.')),
    })

  return (
    <ConfigProvider theme={wizardTheme}>
      <Form
        layout="vertical"
        requiredMark={false}
        disabled={update.isPending}
        initialValues={toFormValues(profile)}
        onFinish={save}
      >
        <PreferencesStep />
        <Button type="primary" htmlType="submit" loading={update.isPending} block>
          Save preferences
        </Button>
      </Form>
    </ConfigProvider>
  )
}

/**
 * What I am looking for, editable from Settings: the same fields onboarding
 * asks, used by the job board's match score.
 */
function JobPreferences() {
  const { data: profile, isError } = useProfile()

  return (
    <section id="preferences">
      <Title level={5}>Job preferences</Title>
      <Paragraph type="secondary">
        The roles, places and salary you want. Jobs are ranked for you by these.
      </Paragraph>
      {isError ? (
        <Paragraph type="secondary">Could not load your preferences.</Paragraph>
      ) : profile ? (
        <PreferencesForm profile={profile} />
      ) : (
        <Spin />
      )}
    </section>
  )
}

export default JobPreferences
