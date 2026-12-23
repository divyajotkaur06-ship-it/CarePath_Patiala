import {
  Alert,
  Box,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControl,
  InputLabel,
  MenuItem,
  Paper,
  Select,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { DemoBadge, EmptyState, ErrorAlert, LoadingBlock, PageHeader, Section, SlotStatusChip } from '../../components/common'
import { directoryApi, staffApi } from '../../services/endpoints'
import type { Slot } from '../../types/api'
import { errorMessage } from '../../utils/errors'
import { addDaysKey, dayKey, formatCalendarDate, formatTime, formatTimeRange, istDateTimeToIso, todayKey } from '../../utils/format'
import { StaffHospitalPicker, useStaffHospital } from './useStaffHospital'

const DURATIONS = [10, 15, 20, 30, 45, 60]

function timeOf(iso: string): string {
  return new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Kolkata', hour: '2-digit', minute: '2-digit', hour12: false }).format(new Date(iso))
}

export function StaffSlotsPage() {
  const { hospitals, hospitalId, setHospitalId } = useStaffHospital()
  const queryClient = useQueryClient()
  const [form, setForm] = useState({ specialtyId: '', doctorId: '', date: addDaysKey(todayKey(), 1), start: '10:00', end: '13:00', duration: 30 })
  const [range, setRange] = useState({ from: todayKey(), to: addDaysKey(todayKey(), 7) })
  const [editing, setEditing] = useState<Slot | null>(null)
  const [editTimes, setEditTimes] = useState({ start: '', end: '' })

  const hospital = useQuery({ queryKey: ['hospital', hospitalId], queryFn: () => directoryApi.hospital(hospitalId!), enabled: !!hospitalId })
  const doctors = useQuery({ queryKey: ['staff', 'doctors', hospitalId], queryFn: () => staffApi.doctors(hospitalId!), enabled: !!hospitalId })
  const slots = useQuery({
    queryKey: ['staff', 'slots', hospitalId, range],
    queryFn: () => staffApi.slots(hospitalId!, { date_from: range.from, date_to: range.to }),
    enabled: !!hospitalId,
  })
  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ['staff'] })
    queryClient.invalidateQueries({ queryKey: ['hospital', hospitalId] })
  }
  const publish = useMutation({
    mutationFn: () =>
      staffApi.bulkSlots({
        hospital_id: hospitalId!, specialty_id: Number(form.specialtyId), doctor_id: form.doctorId ? Number(form.doctorId) : null,
        date: form.date, start_time: form.start, end_time: form.end, duration_minutes: form.duration,
      }),
    onSuccess: refresh,
  })
  const action = useMutation({ mutationFn: ({ id, act }: { id: number; act: 'block' | 'unblock' | 'cancel' }) => staffApi.slotAction(id, act), onSuccess: refresh })
  const edit = useMutation({
    mutationFn: () => {
      const day = dayKey(editing!.start_at)
      return staffApi.updateSlot(editing!.id, { start_at: istDateTimeToIso(day, editTimes.start), end_at: istDateTimeToIso(day, editTimes.end) })
    },
    onSuccess: () => {
      setEditing(null)
      refresh()
    },
  })

  if (!hospitalId) return <EmptyState title="No hospital assigned" />
  const departments = hospital.data?.departments.filter((d) => d.is_bookable) ?? []
  const deptDoctors = (doctors.data ?? []).filter((d) => d.is_active && d.specialties.some((s) => String(s.id) === form.specialtyId))
  const grouped = new Map<string, Slot[]>()
  for (const s of slots.data ?? []) grouped.set(dayKey(s.start_at), [...(grouped.get(dayKey(s.start_at)) ?? []), s])

  return (
    <>
      <PageHeader
        title="Availability"
        subtitle="Publish appointment slots for your departments. Each slot takes one patient. Booked slots cannot be edited; cancel the appointment first."
        actions={<StaffHospitalPicker value={hospitalId} hospitals={hospitals} onChange={setHospitalId} />}
      />
      <Section title="Publish slots">
        <Paper variant="outlined" sx={{ p: 2.5 }}>
          <Box
            component="form"
            onSubmit={(e) => {
              e.preventDefault()
              publish.mutate()
            }}
            sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr', md: '1.4fr 1.4fr 1fr 0.8fr 0.8fr 0.8fr auto' }, alignItems: 'center' }}
          >
            <FormControl required>
              <InputLabel id="d">Department</InputLabel>
              <Select labelId="d" label="Department" value={form.specialtyId} onChange={(e) => setForm({ ...form, specialtyId: String(e.target.value), doctorId: '' })}>
                {departments.map((d) => <MenuItem key={d.id} value={String(d.id)}>{d.name}</MenuItem>)}
              </Select>
            </FormControl>
            <FormControl disabled={!form.specialtyId}>
              <InputLabel id="c">Clinician (optional)</InputLabel>
              <Select labelId="c" label="Clinician (optional)" value={form.doctorId} onChange={(e) => setForm({ ...form, doctorId: String(e.target.value) })}>
                <MenuItem value="">Department slot (assigned by hospital)</MenuItem>
                {deptDoctors.map((d) => <MenuItem key={d.id} value={String(d.id)}>{d.full_name}</MenuItem>)}
              </Select>
            </FormControl>
            <TextField type="date" label="Date" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} slotProps={{ inputLabel: { shrink: true }, htmlInput: { min: todayKey() } }} required />
            <TextField type="time" label="From" value={form.start} onChange={(e) => setForm({ ...form, start: e.target.value })} slotProps={{ inputLabel: { shrink: true } }} required />
            <TextField type="time" label="Until" value={form.end} onChange={(e) => setForm({ ...form, end: e.target.value })} slotProps={{ inputLabel: { shrink: true } }} required />
            <FormControl>
              <InputLabel id="len">Length</InputLabel>
              <Select labelId="len" label="Length" value={form.duration} onChange={(e) => setForm({ ...form, duration: Number(e.target.value) })}>
                {DURATIONS.map((m) => <MenuItem key={m} value={m}>{m} min</MenuItem>)}
              </Select>
            </FormControl>
            <Button type="submit" variant="contained" disabled={!form.specialtyId || publish.isPending} sx={{ height: 56 }}>
              Publish
            </Button>
          </Box>
          <Typography variant="caption" color="text.secondary" component="p" sx={{ mt: 1 }}>
            Times are India Standard Time. Slots already published for the same time, or in the past, are skipped. In this development build,
            new slots are labelled as demo availability.
          </Typography>
          {publish.isError && <Alert severity="error" sx={{ mt: 2 }}>{errorMessage(publish.error)}</Alert>}
          {publish.isSuccess && (
            <Alert severity={publish.data.created.length ? 'success' : 'warning'} sx={{ mt: 2 }}>
              Published {publish.data.created.length} slot{publish.data.created.length === 1 ? '' : 's'}
              {publish.data.skipped.length > 0 && `; skipped ${publish.data.skipped.length} (${[...new Set(publish.data.skipped.map((s) => s.reason.replace(/_/g, ' ').toLowerCase()))].join(', ')})`}.
            </Alert>
          )}
        </Paper>
      </Section>

      <Section
        title="Published slots"
        action={
          <Stack direction="row" spacing={1}>
            <TextField size="small" type="date" label="From" value={range.from} onChange={(e) => setRange({ ...range, from: e.target.value || todayKey() })} slotProps={{ inputLabel: { shrink: true } }} />
            <TextField size="small" type="date" label="To" value={range.to} onChange={(e) => setRange({ ...range, to: e.target.value || range.from })} slotProps={{ inputLabel: { shrink: true } }} />
          </Stack>
        }
      >
        {action.isError && <Alert severity="error" sx={{ mb: 2 }}>{errorMessage(action.error)}</Alert>}
        {slots.isLoading ? (
          <LoadingBlock rows={3} height={50} />
        ) : slots.isError ? (
          <ErrorAlert error={slots.error} onRetry={() => slots.refetch()} />
        ) : grouped.size === 0 ? (
          <EmptyState title="No slots in this date range" description="Publish slots above so patients can book online." />
        ) : (
          <Stack spacing={2}>
            {[...grouped.entries()].map(([day, list]) => (
              <Paper key={day} variant="outlined" sx={{ overflowX: 'auto' }}>
                <Typography variant="h6" component="h3" sx={{ px: 2, pt: 1.5 }}>{formatCalendarDate(day)}</Typography>
                <Table size="small">
                  <TableHead>
                    <TableRow>
                      <TableCell>Time</TableCell>
                      <TableCell>Department</TableCell>
                      <TableCell>Clinician</TableCell>
                      <TableCell>Status</TableCell>
                      <TableCell align="right">Actions</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {list.map((s) => {
                      const future = new Date(s.start_at) > new Date()
                      return (
                        <TableRow key={s.id}>
                          <TableCell sx={{ whiteSpace: 'nowrap' }}>{formatTimeRange(s.start_at, s.end_at)}</TableCell>
                          <TableCell>{s.specialty.name}</TableCell>
                          <TableCell>{s.doctor?.full_name ?? <Typography variant="body2" color="text.secondary" component="span">Department</Typography>}</TableCell>
                          <TableCell><Stack direction="row" spacing={0.5}><SlotStatusChip status={s.status} />{s.is_demo && <DemoBadge />}</Stack></TableCell>
                          <TableCell align="right">
                            {future && (
                              <Stack direction="row" spacing={0.5} sx={{ justifyContent: 'flex-end' }}>
                                {(s.status === 'AVAILABLE' || s.status === 'BLOCKED') && (
                                  <Button size="small" onClick={() => { setEditing(s); setEditTimes({ start: timeOf(s.start_at), end: timeOf(s.end_at) }); edit.reset() }}>Edit</Button>
                                )}
                                {s.status === 'AVAILABLE' && <Button size="small" onClick={() => action.mutate({ id: s.id, act: 'block' })}>Block</Button>}
                                {s.status === 'BLOCKED' && <Button size="small" onClick={() => action.mutate({ id: s.id, act: 'unblock' })}>Reopen</Button>}
                                {(s.status === 'AVAILABLE' || s.status === 'BLOCKED') && (
                                  <Button size="small" color="error" onClick={() => action.mutate({ id: s.id, act: 'cancel' })}>Remove</Button>
                                )}
                              </Stack>
                            )}
                          </TableCell>
                        </TableRow>
                      )
                    })}
                  </TableBody>
                </Table>
              </Paper>
            ))}
          </Stack>
        )}
      </Section>

      <Dialog open={!!editing} onClose={() => setEditing(null)} fullWidth maxWidth="xs">
        <DialogTitle>Edit slot</DialogTitle>
        <DialogContent>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
            {editing && `${editing.specialty.name}, ${formatCalendarDate(dayKey(editing.start_at))} (currently ${formatTime(editing.start_at)})`}
          </Typography>
          <Stack direction="row" spacing={2}>
            <TextField type="time" label="From" value={editTimes.start} onChange={(e) => setEditTimes({ ...editTimes, start: e.target.value })} slotProps={{ inputLabel: { shrink: true } }} />
            <TextField type="time" label="Until" value={editTimes.end} onChange={(e) => setEditTimes({ ...editTimes, end: e.target.value })} slotProps={{ inputLabel: { shrink: true } }} />
          </Stack>
          {edit.isError && <Alert severity="error" sx={{ mt: 2 }}>{errorMessage(edit.error)}</Alert>}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setEditing(null)}>Close</Button>
          <Button variant="contained" disabled={edit.isPending} onClick={() => edit.mutate()}>Save</Button>
        </DialogActions>
      </Dialog>
    </>
  )
}
