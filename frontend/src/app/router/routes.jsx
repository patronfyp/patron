import { createBrowserRouter } from 'react-router-dom'

import {
  ForgotPasswordPage,
  LinkedInCallbackPage,
  LoginPage,
  RegisterPage,
  ResetPasswordPage,
  SelectRolePage,
  SettingsPage,
} from '@/features/auth'
import { ConnectionsPage } from '@/features/connections'
import { CvEditorPage, CvListPage } from '@/features/cv'
import { HomePage } from '@/features/home'
import {
  CompanyJobPage,
  CompanyJobsPage,
  CompanyPage,
  JobDetailPage,
  JobEditorPage,
  JobsBoardPage,
} from '@/features/jobs'
import { PrivacyPage, TermsPage } from '@/features/legal'
import { AllSetPage, OnboardingPage, ResumeOnboardingRedirect } from '@/features/onboarding'
import { EditProfilePage, ProfilePage } from '@/features/profile'
import {
  MyRecommendationsPage,
  MyReferralsPage,
  RecommendationDetailPage,
  ReferralDetailPage,
} from '@/features/recommendations'

import AppLayout from '../layouts/AppLayout'

import ProtectedRoute from './ProtectedRoute'

export const router = createBrowserRouter([
  { path: '/login', element: <LoginPage /> },
  { path: '/register', element: <RegisterPage /> },
  { path: '/forgot-password', element: <ForgotPasswordPage /> },
  { path: '/reset-password', element: <ResetPasswordPage /> },
  { path: '/auth/linkedin/callback', element: <LinkedInCallbackPage /> },
  // Public, whether signed in or not - the register checkbox and the app
  // footer link here (#223).
  { path: '/terms', element: <TermsPage /> },
  { path: '/privacy', element: <PrivacyPage /> },
  {
    path: '/',
    element: <ProtectedRoute />,
    children: [
      // Inside the app shell: sidebar + top navigation. Each `handle` sets the
      // top bar's breadcrumb and heading (see AppLayout).
      {
        element: <AppLayout />,
        children: [
          { index: true, element: <HomePage />, handle: { breadcrumb: ['Home', 'Overview'] } },
          {
            path: 'connections',
            element: <ConnectionsPage />,
            handle: { breadcrumb: ['Home', 'Connections'], title: 'Your network' },
          },
          {
            path: 'jobs',
            element: <JobsBoardPage />,
            handle: { breadcrumb: ['Home', 'Jobs'], title: 'Jobs' },
          },
          {
            path: 'jobs/:jobId',
            element: <JobDetailPage />,
            handle: { breadcrumb: ['Home', 'Jobs', 'Job'], title: null },
          },
          {
            path: 'recommendations',
            element: <MyRecommendationsPage />,
            handle: { breadcrumb: ['Home', 'Recommendations'], title: 'My recommendations' },
          },
          {
            path: 'recommendations/:recommendationId',
            element: <RecommendationDetailPage />,
            handle: { breadcrumb: ['Home', 'Recommendations', 'Review'], title: null },
          },
          {
            path: 'referrals',
            element: <MyReferralsPage />,
            handle: { breadcrumb: ['Home', 'Referrals'], title: 'My referrals' },
          },
          {
            path: 'referrals/:recommendationId',
            element: <ReferralDetailPage />,
            handle: { breadcrumb: ['Home', 'Referrals', 'Referral'], title: null },
          },
          {
            path: 'cvs',
            element: <CvListPage />,
            handle: { breadcrumb: ['Home', 'CV Builder'], title: null },
          },
          {
            path: 'cvs/:cvId',
            element: <CvEditorPage />,
            handle: { breadcrumb: ['Home', 'CV Builder', 'Edit'], title: null },
          },
          {
            path: 'companies/:companyId',
            element: <CompanyPage />,
            handle: { breadcrumb: ['Home', 'Companies'], title: null },
          },
          {
            path: 'company/jobs',
            element: <CompanyJobsPage />,
            handle: { breadcrumb: ['Company', 'Jobs'], title: 'Company jobs' },
          },
          {
            path: 'company/jobs/new',
            element: <JobEditorPage />,
            handle: { breadcrumb: ['Company', 'Jobs', 'New'], title: null },
          },
          {
            path: 'company/jobs/:jobId',
            element: <CompanyJobPage />,
            handle: { breadcrumb: ['Company', 'Jobs', 'Job'], title: null },
          },
          {
            path: 'company/jobs/:jobId/edit',
            element: <JobEditorPage />,
            handle: { breadcrumb: ['Company', 'Jobs', 'Edit'], title: null },
          },
          // Pages with a heading of their own leave the top bar's out (title: null).
          {
            path: 'profile/edit',
            element: <EditProfilePage />,
            handle: { breadcrumb: ['Home', 'Profile', 'Edit'], title: null },
          },
          {
            path: 'profile/:userId',
            element: <ProfilePage />,
            handle: { breadcrumb: ['Home', 'Profile'], title: null },
          },
          {
            path: 'settings',
            element: <SettingsPage />,
            handle: { breadcrumb: ['Home', 'Settings'], title: null },
          },
        ],
      },
      // Full-screen flows, outside the shell.
      { path: 'select-role', element: <SelectRolePage /> },
      { path: 'onboarding', element: <OnboardingPage /> },
      { path: 'onboarding/done', element: <AllSetPage /> },
      // Where sign-in and sign-up land; decides between onboarding and home.
      { path: 'start', element: <ResumeOnboardingRedirect /> },
    ],
  },
])
