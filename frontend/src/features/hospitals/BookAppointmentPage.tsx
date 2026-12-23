import EventBusyOutlinedIcon from '@mui/icons-material/EventBusyOutlined'
import {
  Alert,
  Box,
  Button,
  Divider,
  FormControl,
  InputLabel,
  MenuItem,
  Paper,
  Select,
  Stack,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useMemo, useState } from 'react'
import { Link as RouterLink, useLocation, useNavigate, useParams, useSearchParams } from 'react-router'
import { DemoBadge, EmptyState, ErrorAlert, LoadingBlock, PageHeader } from '../../components/common'
import { useAuth } from '../../hooks/useAuth'
import { appointmentApi, directoryApi } from '../../services/endpoints'
import type { Slot } from '../../types/api'
import { errorCode, errorMessage } from '../../utils/errors'
import { addDaysKey, dayKey, formatCalendarDate, formatDateTime, formatTimeRange, todayKey } from '../../utils/format'

const WINDOW_DAYS = 30

export function BookAppointmentPage() {
  const hospitalId = Number(useParams().hospitalId)
  const [params, setParams] = useSearchParams()
  const specialtyId = Number(params.get('specialty')) || undefined
  const doctorParam = params.get('doctor')
  const doctorId = doctorParam ? Number(doctorParam) : undefined
  const { user } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const queryClient = useQueryClient()
  const [selectedDay, setSelectedDay] = useState<string | null>(null)
  const [selected, setSelected] = useState<Slot | null>(null)

  const hospital = useQuery({ queryKey: ['hospital', hospitalId], queryFn: () => directoryApi.hospital(hospitalId) })
  const doctors = useQuery({ queryKey: ['doctors', hospitalId], queryFn: () => directoryApi.doctors(hospitalId) })
  const from = todayKey()
  const slots = useQuery({
    queryKey: ['slots', hospitalId, specialtyId, doctorId],
    queryFn: () =>
      directoryApi.slots({ hospital_id: hospitalId, specialty_id: specialtyId, doctor_id: doctorId, date_from: from, date_to: addDaysKey(from, WINDOW_DAYS) }),
    enabled: !!specialtyId,
  })

  const book = useMutation({
    mutationFn: (slotId: number) => appointmentApi.book(slotId),
    onSuccess: (appt) => {
      queryClient.invalidateQueries({ queryKey: ['appointments'] })
      queryClient.invalidateQueries({ queryKey: ['hospital', hospitalId] })
      navigate(`/appointments/${appt.id}/confirmation`, { replace: true })
    },
    onError: (err) => {
      if (['SLOT_ALREADY_BOOKED', 'SLOT_UNAVAILABLE', 'SLOT_IN_PAST'].includes(errorCode(err) ?? '')) {
        setSelected(null)
        slots.refetch()
      }
    },
  })

  const byDay = useMemo(() => {
    const groups = new Map<string, Slot[]>()
    for (const s of slots.data ?? []) {
      const key = dayKey(s.start_at)
      groups.set(key, [...(groups.get(key) ?? []), s])
    }
    return groups
  }, [slots.data])
  const days = [...byDay.keys()]
  const activeDay = selectedDay && byDay.has(selectedDay) ? selectedDay : days[0] ?? null

  if (hospital.isLoading) return <LoadingBlock rows={3} height={100} />
  if (hospital.isError || !hospital.data) return <ErrorAlert error={hospital.error} onRetry={() => hospital.refetch()} />
  const h = hospital.data
  const departments = h.departments.filter((d) => d.is_bookable)
  const department = departments.find((d) => d.id === specialtyId)
  const deptDoctors = (doctors.data ?? []).filter((d) => d.specialties.some((s) => s.id === specialtyId))

  const setParam = (key: string, value: string | null) => {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    if (key === 'specialty') next.delete('doctor')
    setParams(next, { replace: true })
    setSelected(null)
    setSelectedDay(null)
    book.reset()
  }

  return (
    <>
      <PageHeader
        back={{ to: `/hospitals/${h.id}`, label: h.name }}
        overline="Available appointments"
        title="Choose a time"
        subtitle={`${h.name}${h.address ? ` · ${h.address}` : ''}`}
      />
      <Box sx={{ display: 'grid', gap: 3, gridTemplateColumns: { xs: '1fr', md: '1fr 340px' }, alignItems: 'start' }}>
        <Stack spacing={2.5}>
          <Paper variant="outlined" sx={{ p: 2.5 }}>
            <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
              <FormControl fullWidth>
                <InputLabel id="dept">Department</InputLabel>
                <Select labelId="dept" label="Department" value={specialtyId ?? ''} onChange={(e) => setParam('specialty', String(e.target.value) || null)}>
                  {departments.map((d) => (
                    <MenuItem key={d.id} value={d.id}>
                      {d.name} {d.available_slot_count > 0 ? `(${d.available_slot_count} open)` : '(none published)'}
                    </MenuItem>
                  ))}
                </Select>
              </FormControl>
              <FormControl fullWidth disabled={!specialtyId}>
                <InputLabel id="doc">Clinician</InputLabel>
                <Select labelId="doc" label="Clinician" value={doctorId ?? ''} onChange={(e) => setParam('doctor', String(e.target.value) || null)}>
                  <MenuItem value="">Any (department slot, assigned by hospital)</MenuItem>
                  {deptDoctors.map((d) => (
                    <MenuItem key={d.id} value={d.id}>
                      {d.full_name}
                      {d.qualification ? `, ${d.qualification}` : ''}
                    </MenuItem>
                  ))}
                </Select>
              </FormControl>
            </Stack>
            {specialtyId && deptDoctors.length === 0 && (
              <Typography variant="caption" color="text.secondary" component="p" sx={{ mt: 1 }}>
                No individual doctors have been added for this department, so slots are department-level and the hospital assigns a clinician.
              </Typography>
            )}
          </Paper>

          {!specialtyId ? (
            <EmptyState title="Select a department" description="Choose the department you want to visit to see its published slots." />
          ) : slots.isLoading ? (
            <LoadingBlock rows={2} height={90} />
          ) : slots.isError ? (
            <ErrorAlert error={slots.error} onRetry={() => slots.refetch()} />
          ) : days.length === 0 ? (
            <EmptyState
              icon={<EventBusyOutlinedIcon />}
              title="No online appointment slots are currently published for this department."
              description={
                <>
                  The hospital has not published online availability for {department?.name ?? 'this department'} in the next {WINDOW_DAYS} days.
                  {h.telephone ? ` You can call ${h.telephone} to arrange a visit.` : ''}
                </>
              }
            />
          ) : (
            <Paper variant="outlined" sx={{ p: 2.5 }}>
              <Typography variant="h5" component="h2" sx={{ mb: 1.5 }}>
                Date
              </Typography>
              <ToggleButtonGroup
                exclusive
                value={activeDay}
                onChange={(_, v: string | null) => {
                  if (v) {
                    setSelectedDay(v)
                    setSelected(null)
                  }
                }}
                aria-label="Appointment date"
                sx={{ flexWrap: 'wrap', gap: 1, '& .MuiToggleButton-root': { border: '1px solid', borderColor: 'divider', borderRadius: '8px !important', px: 1.5 } }}
              >
                {days.map((d) => (
                  <ToggleButton key={d} value={d} sx={{ textTransform: 'none', flexDirection: 'column', lineHeight: 1.3 }}>
                    <span>{formatCalendarDate(d).replace(/, \d{4}$/, '')}</span>
                    <Typography variant="caption" color="text.secondary">
                      {byDay.get(d)?.length} open
                    </Typography>
                  </ToggleButton>
                ))}
              </ToggleButtonGroup>
              <Divider sx={{ my: 2 }} />
              <Typography variant="h5" component="h2" sx={{ mb: 1.5 }}>
                Time (India Standard Time)
              </Typography>
              <Box sx={{ display: 'grid', gap: 1, gridTemplateColumns: 'repeat(auto-fill, minmax(140px, 1fr))' }} role="radiogroup" aria-label="Available times">
                {(activeDay ? byDay.get(activeDay) ?? [] : []).map((s) => (
                  <Button
                    key={s.id}
                    role="radio"
                    aria-checked={selected?.id === s.id}
                    variant={selected?.id === s.id ? 'contained' : 'outlined'}
                    onClick={() => {
                      setSelected(s)
                      book.reset()
                    }}
                    sx={{ flexDirection: 'column', py: 1 }}
                  >
                    <span>{formatTimeRange(s.start_at, s.end_at)}</span>
                    {s.doctor && <Typography variant="caption">{s.doctor.full_name}</Typography>}
                  </Button>
                ))}
              </Box>
            </Paper>
          )}
        </Stack>

        <Paper variant="outlined" sx={{ p: 2.5, position: { md: 'sticky' }, top: { md: 96 } }}>
          <Typography variant="h5" component="h2">
            Your booking
          </Typography>
          {book.isError && (
            <Alert severity="error" sx={{ mt: 2 }} data-testid="booking-error">
              {errorMessage(book.error)}
            </Alert>
          )}
          {!selected ? (
            <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
              Select a date and time to review your booking.
            </Typography>
          ) : (
            <Stack spacing={1.25} sx={{ mt: 1.5 }}>
              {selected.is_demo && <Box><DemoBadge /></Box>}
              <Typography variant="body2"><strong>Hospital:</strong> {h.name}</Typography>
              <Typography variant="body2"><strong>Department:</strong> {selected.specialty.name}</Typography>
              <Typography variant="body2"><strong>Clinician:</strong> {selected.doctor?.full_name ?? 'Assigned by the hospital'}</Typography>
              <Typography variant="body2"><strong>When:</strong> {formatDateTime(selected.start_at)}</Typography>
              <Typography variant="caption" color="text.secondary">
                You can check in on the day of the appointment to receive your queue token. You can cancel online any time before the start time.
              </Typography>
              {!user ? (
                <Button component={RouterLink} to="/login" state={{ from: location.pathname + location.search }} variant="contained" size="large">
                  Sign in to book
                </Button>
              ) : user.role !== 'PATIENT' ? (
                <Alert severity="info">Booking is available to patient accounts.</Alert>
              ) : (
                <Button variant="contained" size="large" disabled={book.isPending} onClick={() => book.mutate(selected.id)}>
                  {book.isPending ? 'Booking…' : 'Confirm booking'}
                </Button>
              )}
            </Stack>
          )}
        </Paper>
      </Box>
    </>
  )
}
