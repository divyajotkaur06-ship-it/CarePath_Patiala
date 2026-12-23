// Types mirroring the FastAPI response schemas (backend/app/schemas).

export type Role = 'PATIENT' | 'HOSPITAL_STAFF' | 'ADMIN'
export type HospitalCategory = 'Government' | 'Private' | 'Unknown'
export type Confidence = 'HIGH' | 'MODERATE' | 'LOW'
export type SlotStatus = 'AVAILABLE' | 'BOOKED' | 'BLOCKED' | 'CANCELLED'
export type AppointmentStatus = 'BOOKED' | 'CANCELLED' | 'CHECKED_IN' | 'IN_CONSULTATION' | 'COMPLETED' | 'NO_SHOW'
export type TokenStatus = 'WAITING' | 'CALLED' | 'COMPLETED' | 'SKIPPED'
export type MatchTier = 'EXACT' | 'RELATED' | 'MULTISPECIALITY_FALLBACK'

export interface ApiErrorBody {
  error: { code: string; message: string; details?: unknown }
}

export interface AssignedHospital {
  id: number
  name: string
}

export interface Me {
  id: number
  email: string
  full_name: string
  role: Role
  is_active: boolean
  created_at: string
  phone: string | null
  hospitals: AssignedHospital[]
}

export interface TokenResponse {
  access_token: string
  token_type: string
  expires_in: number
  user: Me
}

export interface SpecialtyRef {
  id: number
  slug: string
  name: string
}

export interface Specialty extends SpecialtyRef {
  description: string | null
  body_system: string | null
  is_bookable: boolean
  is_active: boolean
  hospital_count: number
  source?: string
}

export interface HospitalSummary {
  id: number
  name: string
  category: HospitalCategory
  address: string | null
  locality: string | null
  pincode: string | null
  telephone: string | null
  telephone_note?: string | null
  verification_source_url: string | null
  is_multispeciality: boolean
  specialties: SpecialtyRef[]
  available_slot_count: number
  match_tier: MatchTier | null
  match_tier_label: string | null
}

export interface Page<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

export interface Department extends SpecialtyRef {
  is_bookable: boolean
  link_source: 'IMPORT' | 'ADMIN'
  source_terms: string | null
  available_slot_count: number
  next_available_at: string | null
}

export interface DoctorBrief {
  id: number
  full_name: string
  qualification: string | null
  specialties?: SpecialtyRef[]
}

export interface Doctor {
  id: number
  hospital_id: number
  full_name: string
  qualification: string | null
  registration_number: string | null
  is_active: boolean
  specialties: SpecialtyRef[]
  created_at: string
}

export interface HospitalDetail extends HospitalSummary {
  district: string | null
  state: string | null
  specialty_raw: string | null
  departments: Department[]
  doctors: DoctorBrief[]
  source_file: string | null
  source_row: number | null
  imported_at: string | null
  manually_edited_at: string | null
  data_notes: { code: string; message: string }[]
  is_active: boolean
}

export interface Facets {
  categories: Record<HospitalCategory, number>
  localities: { value: string; count: number }[]
  pincodes: { value: string; count: number }[]
  total: number
}

export interface Slot {
  id: number
  hospital_id: number
  hospital_name: string
  specialty: SpecialtyRef
  doctor: DoctorBrief | null
  start_at: string
  end_at: string
  status: SlotStatus
  capacity: number
  is_demo: boolean
  note: string | null
}

export interface HospitalContact {
  id: number
  name: string
  address: string | null
  telephone: string | null
  telephone_note?: string | null
  category: HospitalCategory
}

export interface Appointment {
  id: number
  booking_reference: string
  status: AppointmentStatus
  created_at: string
  cancelled_at: string | null
  cancellation_reason: string | null
  checked_in_at: string | null
  completed_at: string | null
  start_at: string
  end_at: string
  is_demo: boolean
  hospital: HospitalContact
  specialty: SpecialtyRef
  doctor: DoctorBrief | null
  patient_name: string | null
  token: { id: number; token_number: number; status: TokenStatus; queue_id: number; checked_in_at: string } | null
  can_cancel: boolean
  can_check_in: boolean
  check_in_date: string
  check_in_state: 'OPEN' | 'NOT_YET' | 'CLOSED' | 'CHECKED_IN'
  cancellation_policy: string
}

export interface QueueStatus {
  appointment_id: number
  booking_reference: string
  token_number: number
  token_status: TokenStatus
  checked_in_at: string
  called_at: string | null
  now_serving: number | null
  waiting_ahead: number
  waiting_total: number
  completed_count: number
  queue: {
    id: number
    service_date: string
    hospital: { id: number; name: string; address: string | null; telephone: string | null }
    specialty: SpecialtyRef
    doctor: DoctorBrief | null
  }
  slot_start_at: string
  slot_end_at: string
  is_demo: boolean
}

export interface GuidanceRecommendation {
  specialty_id: number
  slug: string
  name: string
  confidence: Confidence
  reason: string
  source: 'rules' | 'fallback' | 'llm'
  hospitals: HospitalSummary[]
  hospital_count: number
}

export interface GuidanceResult {
  is_emergency: boolean
  routine_booking_allowed: boolean
  red_flags: { code: string; label: string; matched_phrase: string }[]
  cautions: { code: string; message: string }[]
  concepts: { code: string; label: string; body_system: string; matched_phrase: string }[]
  body_systems: string[]
  child_context: boolean
  confidence: Confidence | null
  fallback_used: boolean
  message: string
  disclaimer: string
  emergency_numbers: { number: string; label: string }[]
  emergency_hospitals: HospitalSummary[]
  recommendations: GuidanceRecommendation[]
  engine: string
}

export interface StaffToken {
  id: number
  token_number: number
  status: TokenStatus
  checked_in_at: string
  called_at: string | null
  completed_at: string | null
  appointment_id: number
  booking_reference: string
  patient_name: string
  slot_start_at: string
  is_demo: boolean
}

export interface StaffQueue {
  id: number
  service_date: string
  is_today: boolean
  specialty: SpecialtyRef
  doctor: DoctorBrief | null
  now_serving: number | null
  counts: Record<TokenStatus, number>
  tokens: StaffToken[]
}

export interface StaffDashboard {
  hospital: { id: number; name: string; address: string | null; telephone: string | null }
  date: string
  is_today: boolean
  appointments_by_status: Record<AppointmentStatus, number>
  appointments_total: number
  checked_in_total: number
  waiting_now: number
  queues: {
    id: number
    specialty: SpecialtyRef
    doctor: DoctorBrief | null
    now_serving: number | null
    waiting: number
    completed: number
    next_token: number | null
  }[]
  next_7_days_schedule: { specialty_id: number; specialty_name: string; AVAILABLE: number; BOOKED: number; BLOCKED: number }[]
  active_doctors: number
}

export interface ImportRunBrief {
  id: number
  status: 'SUCCESS' | 'FAILED'
  started_at: string
  finished_at: string | null
  source_file: string
  source_sha256: string | null
  sheet_name: string | null
  triggered_by: string
  summary: Record<string, unknown> | null
}

export interface ImportWarning {
  severity: 'WARNING' | 'INFO'
  code: string
  source_row: number | null
  field: string | null
  message: string
  raw_value: string | null
}

export interface AdminOverview {
  hospitals_total: number
  hospitals_inactive: number
  hospitals_by_category: Record<HospitalCategory, number>
  hospitals_with_source_url: number
  specialties_total: number
  specialties_linked: number
  users_by_role: Record<Role, number>
  doctors_active: number
  open_future_slots: number
  appointments_today: number
  latest_import: ImportRunBrief | null
}

export interface AdminUser {
  id: number
  email: string
  full_name: string
  role: Role
  is_active: boolean
  created_at: string
  hospitals: AssignedHospital[]
}
