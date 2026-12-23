import {
  Alert,
  Button,
  Checkbox,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControlLabel,
  Paper,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
} from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { AppointmentStatusChip, DemoBadge, EmptyState, ErrorAlert, LoadingBlock, PageHeader } from '../../components/common'
import { staffApi } from '../../services/endpoints'
import type { Appointment } from '../../types/api'
import { errorMessage } from '../../utils/errors'
import { formatTimeRange, todayKey } from '../../utils/format'
import { StaffHospitalPicker, useStaffHospital } from './useStaffHospital'

export function StaffAppointmentsPage() {
  const { hospitals, hospitalId, setHospitalId } = useStaffHospital()
  const queryClient = useQueryClient()
  const [date, setDate] = useState(todayKey())
  const [now] = useState(() => Date.now())
  const [cancelling, setCancelling] = useState<Appointment | null>(null)
  const [reason, setReason] = useState('')
  const [release, setRelease] = useState(false)
  const list = useQuery({
    queryKey: ['staff', 'appointments', hospitalId, date],
    queryFn: () => staffApi.appointments(hospitalId!, date),
    enabled: !!hospitalId,
  })
  const refresh = () => queryClient.invalidateQueries({ queryKey: ['staff'] })
  const checkIn = useMutation({ mutationFn: (id: number) => staffApi.checkIn(id), onSuccess: refresh })
  const noShow = useMutation({ mutationFn: (id: number) => staffApi.noShow(id), onSuccess: refresh })
  const cancel = useMutation({
    mutationFn: () => staffApi.cancelAppointment(cancelling!.id, reason, release),
    onSuccess: () => {
      setCancelling(null)
      refresh()
    },
  })
  const actionError = checkIn.error ?? noShow.error
  if (!hospitalId) return <EmptyState title="No hospital assigned" />

  return (
    <>
      <PageHeader
        title="Appointments"
        subtitle="Check patients in on the day (issues their token), mark missed appointments or cancel on behalf of the hospital."
        actions={<StaffHospitalPicker value={hospitalId} hospitals={hospitals} onChange={setHospitalId} />}
      />
      <TextField type="date" label="Date" value={date} onChange={(e) => setDate(e.target.value || todayKey())} sx={{ maxWidth: 220, mb: 2 }} slotProps={{ inputLabel: { shrink: true } }} />
      {actionError && <Alert severity="error" sx={{ mb: 2 }}>{errorMessage(actionError)}</Alert>}
      {list.isLoading ? (
        <LoadingBlock rows={3} height={60} />
      ) : list.isError ? (
        <ErrorAlert error={list.error} onRetry={() => list.refetch()} />
      ) : list.data && list.data.length > 0 ? (
        <Paper variant="outlined" sx={{ overflowX: 'auto' }}>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Time</TableCell>
                <TableCell>Reference</TableCell>
                <TableCell>Patient</TableCell>
                <TableCell>Department / clinician</TableCell>
                <TableCell>Status</TableCell>
                <TableCell>Token</TableCell>
                <TableCell align="right">Actions</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {list.data.map((a) => (
                <TableRow key={a.id}>
                  <TableCell sx={{ whiteSpace: 'nowrap' }}>{formatTimeRange(a.start_at, a.end_at)}</TableCell>
                  <TableCell sx={{ fontFamily: 'monospace' }}>{a.booking_reference}</TableCell>
                  <TableCell>{a.patient_name}</TableCell>
                  <TableCell>{a.specialty.name}{a.doctor ? ` · ${a.doctor.full_name}` : ''}</TableCell>
                  <TableCell><Stack direction="row" spacing={0.5}><AppointmentStatusChip status={a.status} />{a.is_demo && <DemoBadge />}</Stack></TableCell>
                  <TableCell>{a.token?.token_number ?? '—'}</TableCell>
                  <TableCell align="right">
                    <Stack direction="row" spacing={1} sx={{ justifyContent: 'flex-end' }}>
                      {a.can_check_in && (
                        <Button size="small" variant="contained" disabled={checkIn.isPending} onClick={() => checkIn.mutate(a.id)}>Check in</Button>
                      )}
                      {a.status === 'BOOKED' && new Date(a.start_at).getTime() < now && (
                        <Button size="small" onClick={() => noShow.mutate(a.id)}>Mark missed</Button>
                      )}
                      {a.status === 'BOOKED' && (
                        <Button size="small" color="error" onClick={() => { setCancelling(a); setReason(''); setRelease(false); cancel.reset() }}>Cancel</Button>
                      )}
                    </Stack>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Paper>
      ) : (
        <EmptyState title="No appointments on this date" />
      )}

      <Dialog open={!!cancelling} onClose={() => setCancelling(null)} fullWidth maxWidth="xs">
        <DialogTitle>Cancel appointment {cancelling?.booking_reference}</DialogTitle>
        <DialogContent>
          <TextField label="Reason shown to the patient" value={reason} onChange={(e) => setReason(e.target.value.slice(0, 255))} sx={{ mt: 1 }} required />
          <FormControlLabel sx={{ mt: 1 }} control={<Checkbox checked={release} onChange={(e) => setRelease(e.target.checked)} />} label="Release the slot so another patient can book it" />
          {cancel.isError && <Alert severity="error" sx={{ mt: 1 }}>{errorMessage(cancel.error)}</Alert>}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setCancelling(null)}>Close</Button>
          <Button color="error" variant="contained" disabled={!reason.trim() || cancel.isPending} onClick={() => cancel.mutate()}>Cancel appointment</Button>
        </DialogActions>
      </Dialog>
    </>
  )
}
