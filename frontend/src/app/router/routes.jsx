import { createBrowserRouter } from 'react-router-dom'

import {
  ForgotPasswordPage,
  LinkedInCallbackPage,
  LoginPage,
  RegisterPage,
  ResetPasswordPage,
  SelectRolePage,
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
import NotFoundPage from '../pages/NotFoundPage'
import RouteErrorPage from '../pages/RouteErrorPage'
import SettingsScreen from '../pages/SettingsScreen'

import ProtectedRoute from './ProtectedRoute'

// Every top-level route shows the same error page if something on it fails to render.
const routes = [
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
            handle: {
              breadcrumb: [{ label: 'Home', to: '/' }, 'Connections'],
              title: 'Your network',
            },
          },
          {
            path: 'jobs',
            element: <JobsBoardPage />,
            handle: { breadcrumb: [{ label: 'Home', to: '/' }, 'Jobs'], title: 'Jobs' },
          },
          {
            path: 'jobs/:jobId',
            element: <JobDetailPage />,
            handle: {
              breadcrumb: [{ label: 'Home', to: '/' }, { label: 'Jobs', to: '/jobs' }, 'Job'],
              title: null,
            },
          },
          {
            path: 'recommendations',
            element: <MyRecommendationsPage />,
            handle: {
              breadcrumb: [{ label: 'Home', to: '/' }, 'Recommendations'],
              title: 'My recommendations',
            },
          },
          {
            path: 'recommendations/:recommendationId',
            element: <RecommendationDetailPage />,
            handle: {
              breadcrumb: [
                { label: 'Home', to: '/' },
                { label: 'Recommendations', to: '/recommendations' },
                'Review',
              ],
              title: null,
            },
          },
          {
            path: 'referrals',
            element: <MyReferralsPage />,
            handle: {
              breadcrumb: [{ label: 'Home', to: '/' }, 'Referrals'],
              title: 'My referrals',
            },
          },
          {
            path: 'referrals/:recommendationId',
            element: <ReferralDetailPage />,
            handle: {
              breadcrumb: [
                { label: 'Home', to: '/' },
                { label: 'Referrals', to: '/referrals' },
                'Referral',
              ],
              title: null,
            },
          },
          {
            path: 'cvs',
            element: <CvListPage />,
            handle: { breadcrumb: [{ label: 'Home', to: '/' }, 'CV Builder'], title: null },
          },
          {
            path: 'cvs/:cvId',
            element: <CvEditorPage />,
            handle: {
              breadcrumb: [{ label: 'Home', to: '/' }, { label: 'CV Builder', to: '/cvs' }, 'Edit'],
              title: null,
            },
          },
          {
            path: 'companies/:companyId',
            element: <CompanyPage />,
            handle: {
              breadcrumb: [{ label: 'Home', to: '/' }, { label: 'Jobs', to: '/jobs' }, 'Company'],
              title: null,
            },
          },
          {
            path: 'company/jobs',
            element: <CompanyJobsPage />,
            handle: {
              breadcrumb: [{ label: 'Home', to: '/' }, 'Company jobs'],
              title: 'Company jobs',
            },
          },
          {
            path: 'company/jobs/new',
            element: <JobEditorPage />,
            handle: {
              breadcrumb: [
                { label: 'Home', to: '/' },
                { label: 'Company jobs', to: '/company/jobs' },
                'New job',
              ],
              title: null,
            },
          },
          {
            path: 'company/jobs/:jobId',
            element: <CompanyJobPage />,
            handle: {
              breadcrumb: [
                { label: 'Home', to: '/' },
                { label: 'Company jobs', to: '/company/jobs' },
                'Job',
              ],
              title: null,
            },
          },
          {
            path: 'company/jobs/:jobId/edit',
            element: <JobEditorPage />,
            handle: {
              breadcrumb: [
                { label: 'Home', to: '/' },
                { label: 'Company jobs', to: '/company/jobs' },
                'Edit job',
              ],
              title: null,
            },
          },
          // Pages with a heading of their own leave the top bar's out (title: null).
          {
            path: 'profile/edit',
            element: <EditProfilePage />,
            handle: {
              breadcrumb: [
                { label: 'Home', to: '/' },
                { label: 'Profile', to: '/profile/:me' },
                'Edit',
              ],
              title: null,
            },
          },
          {
            path: 'profile/:userId',
            element: <ProfilePage />,
            handle: { breadcrumb: [{ label: 'Home', to: '/' }, 'Profile'], title: null },
          },
          {
            path: 'settings',
            element: <SettingsScreen />,
            handle: { breadcrumb: [{ label: 'Home', to: '/' }, 'Settings'], title: null },
          },
          {
            path: '*',
            element: <NotFoundPage />,
            handle: { breadcrumb: [{ label: 'Home', to: '/' }, 'Not found'], title: null },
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
]

export const router = createBrowserRouter(
  routes.map((route) => ({ ...route, errorElement: <RouteErrorPage /> })),
)
