import type { ReactNode } from 'react'
import { createBrowserRouter, RouterProvider } from 'react-router'
import { RequireAuth } from './components/RequireAuth'
import { AdminHospitalEditPage } from './features/admin/AdminHospitalEditPage'
import { AdminHospitalsPage } from './features/admin/AdminHospitalsPage'
import { AdminImportPage } from './features/admin/AdminImportPage'
import { AdminOperationsPage } from './features/admin/AdminOperationsPage'
import { AdminOverviewPage } from './features/admin/AdminOverviewPage'
import { AdminSpecialtiesPage } from './features/admin/AdminSpecialtiesPage'
import { AdminUsersPage } from './features/admin/AdminUsersPage'
import { AppointmentDetailPage } from './features/appointments/AppointmentDetailPage'
import { BookingConfirmationPage } from './features/appointments/BookingConfirmationPage'
import { CheckInPage } from './features/appointments/CheckInPage'
import { MyAppointmentsPage } from './features/appointments/MyAppointmentsPage'
import { PatientDashboardPage } from './features/appointments/PatientDashboardPage'
import { QueuePage } from './features/appointments/QueuePage'
import { GuidancePage } from './features/guidance/GuidancePage'
import { GuidanceResultsPage } from './features/guidance/GuidanceResultsPage'
import { BookAppointmentPage } from './features/hospitals/BookAppointmentPage'
import { HospitalDetailPage } from './features/hospitals/HospitalDetailPage'
import { HospitalSearchPage } from './features/hospitals/HospitalSearchPage'
import { StaffAppointmentsPage } from './features/staff/StaffAppointmentsPage'
import { StaffDashboardPage } from './features/staff/StaffDashboardPage'
import { StaffDoctorsPage } from './features/staff/StaffDoctorsPage'
import { StaffQueuePage } from './features/staff/StaffQueuePage'
import { StaffSlotsPage } from './features/staff/StaffSlotsPage'
import { AppLayout } from './layouts/AppLayout'
import { HomePage } from './pages/HomePage'
import { LoginPage } from './pages/LoginPage'
import { NotFoundPage } from './pages/NotFoundPage'
import { ProfilePage } from './pages/ProfilePage'
import { RegisterPage } from './pages/RegisterPage'
import { SafetyPage } from './pages/SafetyPage'

const patient = (el: ReactNode) => <RequireAuth roles={['PATIENT']}>{el}</RequireAuth>
const staff = (el: ReactNode) => <RequireAuth roles={['HOSPITAL_STAFF']}>{el}</RequireAuth>
const admin = (el: ReactNode) => <RequireAuth roles={['ADMIN']}>{el}</RequireAuth>

export const routes = [
  {
    element: <AppLayout />,
    children: [
      { path: '/', element: <HomePage /> },
      { path: '/login', element: <LoginPage /> },
      { path: '/register', element: <RegisterPage /> },
      { path: '/safety', element: <SafetyPage /> },
      { path: '/guidance', element: <GuidancePage /> },
      { path: '/guidance/results', element: <GuidanceResultsPage /> },
      { path: '/hospitals', element: <HospitalSearchPage /> },
      { path: '/hospitals/:hospitalId', element: <HospitalDetailPage /> },
      { path: '/hospitals/:hospitalId/book', element: <BookAppointmentPage /> },
      { path: '/profile', element: <RequireAuth><ProfilePage /></RequireAuth> },
      { path: '/dashboard', element: patient(<PatientDashboardPage />) },
      { path: '/appointments', element: patient(<MyAppointmentsPage />) },
      { path: '/appointments/:appointmentId', element: patient(<AppointmentDetailPage />) },
      { path: '/appointments/:appointmentId/confirmation', element: patient(<BookingConfirmationPage />) },
      { path: '/appointments/:appointmentId/check-in', element: patient(<CheckInPage />) },
      { path: '/appointments/:appointmentId/queue', element: patient(<QueuePage />) },
      { path: '/staff', element: staff(<StaffDashboardPage />) },
      { path: '/staff/queue', element: staff(<StaffQueuePage />) },
      { path: '/staff/appointments', element: staff(<StaffAppointmentsPage />) },
      { path: '/staff/slots', element: staff(<StaffSlotsPage />) },
      { path: '/staff/doctors', element: staff(<StaffDoctorsPage />) },
      { path: '/admin', element: admin(<AdminOverviewPage />) },
      { path: '/admin/hospitals', element: admin(<AdminHospitalsPage />) },
      { path: '/admin/hospitals/:hospitalId', element: admin(<AdminHospitalEditPage />) },
      { path: '/admin/users', element: admin(<AdminUsersPage />) },
      { path: '/admin/specialties', element: admin(<AdminSpecialtiesPage />) },
      { path: '/admin/operations', element: admin(<AdminOperationsPage />) },
      { path: '/admin/import', element: admin(<AdminImportPage />) },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]

const router = createBrowserRouter(routes)

export function App() {
  return <RouterProvider router={router} />
}
