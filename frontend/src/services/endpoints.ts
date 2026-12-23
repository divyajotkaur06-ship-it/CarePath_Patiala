import type {
  AdminOverview,
  AdminUser,
  Appointment,
  Doctor,
  Facets,
  GuidanceResult,
  HospitalCategory,
  HospitalDetail,
  HospitalSummary,
  ImportRunBrief,
  ImportWarning,
  Me,
  Page,
  QueueStatus,
  Role,
  Slot,
  SlotStatus,
  Specialty,
  StaffDashboard,
  StaffQueue,
  TokenResponse,
} from '../types/api'
import { api } from './api'

export interface HospitalSearchParams {
  q?: string
  specialty?: string
  category?: HospitalCategory | ''
  pincode?: string
  locality?: string
  has_slots?: boolean
  page?: number
  page_size?: number
}

export const authApi = {
  login: (email: string, password: string) => api.post<TokenResponse>('/auth/login', { email, password }),
  register: (body: { full_name: string; email: string; password: string; phone?: string | null }) =>
    api.post<TokenResponse>('/auth/register', body),
  me: () => api.get<Me>('/auth/me'),
  logout: () => api.post<void>('/auth/logout'),
  updateProfile: (body: { full_name?: string; phone?: string | null }) => api.patch<Me>('/auth/me', body),
  changePassword: (current_password: string, new_password: string) =>
    api.post<void>('/auth/me/password', { current_password, new_password }),
}

export const directoryApi = {
  specialties: (bookableOnly = false) => api.get<Specialty[]>('/specialties', { bookable_only: bookableOnly || undefined }),
  search: (params: HospitalSearchParams) => api.get<Page<HospitalSummary>>('/hospitals', { ...params }),
  facets: () => api.get<Facets>('/hospitals/facets'),
  match: (specialty: string, category?: HospitalCategory | '') =>
    api.get<HospitalSummary[]>('/hospitals/match', { specialty, category }),
  hospital: (id: number) => api.get<HospitalDetail>(`/hospitals/${id}`),
  doctors: (hospitalId: number) => api.get<Doctor[]>('/doctors', { hospital_id: hospitalId }),
  slots: (params: { hospital_id: number; specialty_id?: number; doctor_id?: number; date_from?: string; date_to?: string }) =>
    api.get<Slot[]>('/slots', params),
}

export const guidanceApi = {
  analyse: (text: string) => api.post<GuidanceResult>('/guidance', { text }),
}

export const appointmentApi = {
  book: (slotId: number) => api.post<Appointment>('/appointments', { slot_id: slotId }),
  mine: (scope: 'all' | 'upcoming' | 'past' = 'all') => api.get<Appointment[]>('/appointments', { scope }),
  get: (id: number) => api.get<Appointment>(`/appointments/${id}`),
  cancel: (id: number, reason?: string) => api.post<Appointment>(`/appointments/${id}/cancel`, { reason: reason || null }),
  checkIn: (appointmentId: number) => api.post<QueueStatus>('/checkin', { appointment_id: appointmentId }),
  queueStatus: (appointmentId: number) => api.get<QueueStatus>(`/queues/appointments/${appointmentId}`),
}

export const staffApi = {
  hospitals: () => api.get<{ id: number; name: string }[]>('/staff/hospitals'),
  dashboard: (hospitalId: number, date?: string) =>
    api.get<StaffDashboard>(`/staff/hospitals/${hospitalId}/dashboard`, { date }),
  appointments: (hospitalId: number, date?: string) =>
    api.get<Appointment[]>(`/staff/hospitals/${hospitalId}/appointments`, { date }),
  slots: (hospitalId: number, params: { date_from?: string; date_to?: string; specialty_id?: number; status?: SlotStatus }) =>
    api.get<Slot[]>(`/staff/hospitals/${hospitalId}/slots`, params),
  doctors: (hospitalId: number) => api.get<Doctor[]>(`/staff/hospitals/${hospitalId}/doctors`),
  createSlot: (body: { hospital_id: number; specialty_id: number; doctor_id?: number | null; start_at: string; end_at: string; note?: string | null }) =>
    api.post<Slot>('/slots', body),
  bulkSlots: (body: {
    hospital_id: number
    specialty_id: number
    doctor_id?: number | null
    date: string
    start_time: string
    end_time: string
    duration_minutes: number
  }) => api.post<{ created: Slot[]; skipped: { start_at: string; reason: string }[] }>('/slots/bulk', body),
  updateSlot: (id: number, body: { start_at?: string; end_at?: string; doctor_id?: number | null; clear_doctor?: boolean; note?: string }) =>
    api.patch<Slot>(`/slots/${id}`, body),
  slotAction: (id: number, action: 'block' | 'unblock' | 'cancel') => api.post<Slot>(`/slots/${id}/${action}`),
  createDoctor: (body: { hospital_id: number; full_name: string; qualification?: string | null; registration_number?: string | null; specialty_ids: number[] }) =>
    api.post<Doctor>('/doctors', body),
  updateDoctor: (id: number, body: Partial<{ full_name: string; qualification: string | null; registration_number: string | null; specialty_ids: number[]; is_active: boolean }>) =>
    api.patch<{ doctor: Doctor; blocked_future_slots: number }>(`/doctors/${id}`, body),
  queues: (hospitalId: number, date?: string) => api.get<StaffQueue[]>('/queues', { hospital_id: hospitalId, date }),
  callNext: (queueId: number) => api.post<{ token_number: number }>(`/queues/${queueId}/call-next`),
  completeToken: (tokenId: number) => api.post(`/queues/tokens/${tokenId}/complete`),
  skipToken: (tokenId: number) => api.post(`/queues/tokens/${tokenId}/skip`),
  checkIn: (appointmentId: number) => api.post<QueueStatus>('/checkin', { appointment_id: appointmentId }),
  cancelAppointment: (id: number, reason: string, releaseSlot: boolean) =>
    api.post<Appointment>(`/staff/appointments/${id}/cancel`, { reason, release_slot: releaseSlot }),
  noShow: (id: number) => api.post<Appointment>(`/staff/appointments/${id}/no-show`),
}

export const adminApi = {
  overview: () => api.get<AdminOverview>('/admin/overview'),
  hospitals: (params: { q?: string; category?: HospitalCategory | ''; page?: number; page_size?: number }) =>
    api.get<Page<HospitalSummary>>('/admin/hospitals', params),
  hospital: (id: number) => api.get<HospitalDetail>(`/admin/hospitals/${id}`),
  sourceRecord: (id: number) =>
    api.get<{ source_file: string | null; source_row: number | null; category_raw: string | null; specialty_raw: string | null; verification_source_raw: string | null; raw_record: Record<string, { type: string; value: string } | null> | null }>(
      `/admin/hospitals/${id}/source-record`,
    ),
  updateHospital: (id: number, body: Partial<{ name: string; category: HospitalCategory; address: string | null; telephone: string | null; pincode: string | null; locality: string | null; verification_source_url: string | null; is_active: boolean }>) =>
    api.patch<HospitalDetail>(`/admin/hospitals/${id}`, body),
  linkSpecialty: (hospitalId: number, specialtyId: number) =>
    api.post<HospitalDetail>(`/admin/hospitals/${hospitalId}/specialties`, { specialty_id: specialtyId }),
  unlinkSpecialty: (hospitalId: number, specialtyId: number) =>
    api.delete<void>(`/admin/hospitals/${hospitalId}/specialties/${specialtyId}`),
  specialties: () => api.get<Specialty[]>('/admin/specialties'),
  createSpecialty: (body: { name: string; description?: string | null; is_bookable: boolean }) =>
    api.post<Specialty>('/admin/specialties', body),
  updateSpecialty: (id: number, body: Partial<{ description: string | null; is_bookable: boolean; is_active: boolean }>) =>
    api.patch<Specialty>(`/admin/specialties/${id}`, body),
  users: (params: { role?: Role | ''; q?: string; page?: number; page_size?: number }) =>
    api.get<Page<AdminUser>>('/admin/users', params),
  createUser: (body: { email: string; full_name: string; password: string; role: Role; hospital_ids: number[] }) =>
    api.post<AdminUser>('/admin/users', body),
  updateUser: (id: number, body: Partial<{ full_name: string; is_active: boolean; hospital_ids: number[] }>) =>
    api.patch<AdminUser>(`/admin/users/${id}`, body),
  runImport: () => api.post<ImportRunBrief & { warnings: ImportWarning[] }>('/admin/import'),
  importRuns: () => api.get<ImportRunBrief[]>('/admin/import/runs'),
  importRun: (id: number) => api.get<ImportRunBrief & { warnings: ImportWarning[] }>(`/admin/import/runs/${id}`),
  appointments: (params: { hospital_id?: number; date?: string; status?: string; page?: number; page_size?: number }) =>
    api.get<Page<Appointment>>('/admin/appointments', params),
  queues: (hospitalId: number, date?: string) => api.get<StaffQueue[]>('/admin/queues', { hospital_id: hospitalId, date }),
}
