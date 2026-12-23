import type { GuidanceResult, HospitalDetail, HospitalSummary, Me, Slot } from '../types/api'

export const patientMe: Me = {
  id: 7, email: 'patient.demo@example.com', full_name: 'Demo Patient', role: 'PATIENT', is_active: true,
  created_at: '2026-09-01T00:00:00Z', phone: null, hospitals: [],
}

export const parkSummary: HospitalSummary = {
  id: 10, name: 'Park Hospital, Patiala', category: 'Private', address: 'Urban Estate, Phase-1, Opp. New Bus Stand, Patiala',
  locality: 'Patiala', pincode: '147002', telephone: '07448000000',
  verification_source_url: 'https://www.parkhospital.in/patiala/park-hospital-patiala', is_multispeciality: false,
  specialties: [
    { id: 3, slug: 'cardiology', name: 'Cardiology' },
    { id: 5, slug: 'orthopaedics', name: 'Orthopaedics' },
  ],
  available_slot_count: 2, match_tier: 'EXACT', match_tier_label: 'Lists this department',
}

export const aroraSummary: HospitalSummary = {
  id: 33, name: 'Arora hospital', category: 'Private', address: null, locality: null, pincode: '147001',
  telephone: '7307772257', verification_source_url: null, is_multispeciality: false,
  specialties: [{ id: 5, slug: 'orthopaedics', name: 'Orthopaedics' }], available_slot_count: 0,
  match_tier: 'EXACT', match_tier_label: 'Lists this department',
}

export const parkDetail: HospitalDetail = {
  ...parkSummary,
  district: 'Patiala', state: 'Punjab', specialty_raw: 'Cardiology, orthopaedics', source_file: 'Patiala_Hospitals_Verified.xlsx',
  source_row: 10, imported_at: '2026-09-28T00:00:00Z', manually_edited_at: null, data_notes: [], is_active: true, doctors: [],
  departments: [
    { id: 3, slug: 'cardiology', name: 'Cardiology', is_bookable: true, link_source: 'IMPORT', source_terms: 'Cardiology', available_slot_count: 2, next_available_at: '2026-10-06T04:30:00Z' },
    { id: 5, slug: 'orthopaedics', name: 'Orthopaedics', is_bookable: true, link_source: 'IMPORT', source_terms: 'orthopaedics', available_slot_count: 0, next_available_at: null },
  ],
}

export const slot = (id: number, startIso: string): Slot => ({
  id, hospital_id: 10, hospital_name: 'Park Hospital, Patiala', specialty: { id: 3, slug: 'cardiology', name: 'Cardiology' },
  doctor: null, start_at: startIso, end_at: new Date(new Date(startIso).getTime() + 30 * 60000).toISOString(),
  status: 'AVAILABLE', capacity: 1, is_demo: true, note: null,
})

export const emergencyResult: GuidanceResult = {
  is_emergency: true, routine_booking_allowed: false,
  red_flags: [{ code: 'CHEST_PAIN', label: 'Chest pain, pressure or tightness', matched_phrase: 'chest pain' }],
  cautions: [], concepts: [], body_systems: [], child_context: false, confidence: null, fallback_used: false,
  message: 'Your description includes signs that may need urgent medical attention. Please do not wait for a routine appointment.',
  disclaimer: 'This is navigation guidance... It is not a diagnosis.',
  emergency_numbers: [{ number: '112', label: 'National emergency number (India)' }, { number: '108', label: 'Ambulance / medical emergency' }],
  emergency_hospitals: [{ ...parkSummary, specialties: [{ id: 29, slug: 'emergency-trauma', name: 'Emergency & Trauma Care' }] }],
  recommendations: [], engine: 'rules-v1',
}

export const routineResult: GuidanceResult = {
  is_emergency: false, routine_booking_allowed: true, red_flags: [], cautions: [],
  concepts: [{ code: 'joint_pain', label: 'Joint pain, stiffness or swelling', body_system: 'Bones, joints & muscles', matched_phrase: 'knee pain' }],
  body_systems: ['Bones, joints & muscles'], child_context: false, confidence: 'HIGH', fallback_used: false,
  message: 'Based on the symptoms you described, an assessment in Orthopaedics may be appropriate.',
  disclaimer: 'It is not a diagnosis.', emergency_numbers: [], emergency_hospitals: [],
  recommendations: [{
    specialty_id: 5, slug: 'orthopaedics', name: 'Orthopaedics', confidence: 'HIGH', reason: 'Matched: joint pain.', source: 'rules',
    hospitals: [parkSummary, aroraSummary], hospital_count: 2,
  }],
  engine: 'rules-v1',
}
