import { FormControl, InputLabel, MenuItem, Select } from '@mui/material'
import { useEffect, useState } from 'react'
import { useAuth } from '../../hooks/useAuth'

const KEY = 'carepath.staff.hospital'

/** The hospital a staff member is currently working on (only ever one they are assigned to). */
export function useStaffHospital() {
  const { user } = useAuth()
  const hospitals = user?.hospitals ?? []
  const [stored, setStored] = useState<number | null>(() => {
    try {
      const v = Number(localStorage.getItem(KEY))
      return Number.isFinite(v) && v > 0 ? v : null
    } catch {
      return null
    }
  })
  const hospitalId = hospitals.some((h) => h.id === stored) ? stored : hospitals[0]?.id ?? null
  useEffect(() => {
    try {
      if (hospitalId) localStorage.setItem(KEY, String(hospitalId))
    } catch {
      /* ignore */
    }
  }, [hospitalId])
  return { hospitals, hospitalId, hospital: hospitals.find((h) => h.id === hospitalId) ?? null, setHospitalId: setStored }
}

export function StaffHospitalPicker({ value, hospitals, onChange }: { value: number | null; hospitals: { id: number; name: string }[]; onChange: (id: number) => void }) {
  if (hospitals.length <= 1) return null
  return (
    <FormControl size="small" sx={{ minWidth: 260 }}>
      <InputLabel id="staff-hospital">Hospital</InputLabel>
      <Select labelId="staff-hospital" label="Hospital" value={value ?? ''} onChange={(e) => onChange(Number(e.target.value))}>
        {hospitals.map((h) => (
          <MenuItem key={h.id} value={h.id}>
            {h.name}
          </MenuItem>
        ))}
      </Select>
    </FormControl>
  )
}
