import {
  Alert,
  Box,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
  Paper,
  Stack,
  TextField,
  Typography,
} from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link as RouterLink, useParams } from 'react-router'
import { AppointmentStatusChip, DemoBadge, ErrorAlert, LoadingBlock, PageHeader } from '../../components/common'
import { appointmentApi } from '../../services/endpoints'
import { errorMessage } from '../../utils/errors'
import { formatCalendarDate, formatDateTime } from '../../utils/format'
import { AppointmentFacts } from './AppointmentSummary'

export function AppointmentDetailPage() {
  const id = Number(useParams().appointmentId)
  const queryClient = useQueryClient()
  const [confirmOpen, setConfirmOpen] = useState(false)
  const [reason, setReason] = useState('')
  const query = useQuery({ queryKey: ['appointments', 'detail', id], queryFn: () => appointmentApi.get(id) })
  const cancel = useMutation({
    mutationFn: () => appointmentApi.cancel(id, reason.trim()),
    onSuccess: (appt) => {
      queryClient.setQueryData(['appointments', 'detail', id], appt)
      queryClient.invalidateQueries({ queryKey: ['appointments'] })
      setConfirmOpen(false)
    },
  })

  if (query.isLoading) return <LoadingBlock rows={3} height={100} />
  if (query.isError || !query.data) return <ErrorAlert error={query.error} onRetry={() => query.refetch()} />
  const appt = query.data

  return (
    <>
      <PageHeader
        back={{ to: '/appointments', label: 'My appointments' }}
        title={appt.specialty.name}
        subtitle={appt.hospital.name}
        actions={<AppointmentStatusChip status={appt.status} />}
      />
      <Box sx={{ display: 'grid', gap: 3, gridTemplateColumns: { xs: '1fr', md: '1fr 320px' }, alignItems: 'start' }}>
        <Paper variant="outlined" sx={{ p: 3 }}>
          {appt.is_demo && (
            <Alert severity="warning" icon={false} sx={{ mb: 2 }}>
              <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
                <DemoBadge />
                <span>This booking uses development demo availability. It is not a real appointment with the hospital.</span>
              </Stack>
            </Alert>
          )}
          <AppointmentFacts appt={appt} />
          {appt.status === 'CANCELLED' && (
            <Alert severity="info" sx={{ mt: 2 }}>
              Cancelled {appt.cancelled_at ? formatDateTime(appt.cancelled_at) : ''}
              {appt.cancellation_reason ? `: ${appt.cancellation_reason}` : ''}
            </Alert>
          )}
        </Paper>
        <Stack spacing={2}>
          <Paper variant="outlined" sx={{ p: 2.5 }}>
            <Typography variant="h5" component="h2">
              Check-in & token
            </Typography>
            {appt.token ? (
              <>
                <Typography sx={{ mt: 1 }}>
                  Checked in. Your token is <strong>{appt.token.token_number}</strong>.
                </Typography>
                <Button component={RouterLink} to={`/appointments/${appt.id}/queue`} variant="contained" sx={{ mt: 1.5 }} fullWidth>
                  View queue status
                </Button>
              </>
            ) : appt.check_in_state === 'OPEN' ? (
              <>
                <Typography variant="body2" sx={{ mt: 1 }}>
                  Check-in is open today. Check in when you arrive to receive your digital token.
                </Typography>
                <Button component={RouterLink} to={`/appointments/${appt.id}/check-in`} variant="contained" sx={{ mt: 1.5 }} fullWidth>
                  Check in
                </Button>
              </>
            ) : appt.check_in_state === 'NOT_YET' ? (
              <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
                Check-in opens on {formatCalendarDate(appt.check_in_date)}, the day of your appointment. A token is issued when you check in.
              </Typography>
            ) : (
              <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
                Online check-in is not available for this appointment.
              </Typography>
            )}
          </Paper>
          <Paper variant="outlined" sx={{ p: 2.5 }}>
            <Typography variant="h5" component="h2">
              Cancellation
            </Typography>
            <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
              {appt.cancellation_policy}
            </Typography>
            {appt.can_cancel && (
              <Button color="error" variant="outlined" sx={{ mt: 1.5 }} fullWidth onClick={() => setConfirmOpen(true)}>
                Cancel appointment
              </Button>
            )}
          </Paper>
        </Stack>
      </Box>

      <Dialog open={confirmOpen} onClose={() => setConfirmOpen(false)} fullWidth maxWidth="xs">
        <DialogTitle>Cancel this appointment?</DialogTitle>
        <DialogContent>
          <DialogContentText>
            {appt.specialty.name} at {appt.hospital.name}, {formatDateTime(appt.start_at)}. The slot will be released for other patients.
          </DialogContentText>
          <TextField label="Reason (optional)" value={reason} onChange={(e) => setReason(e.target.value.slice(0, 255))} sx={{ mt: 2 }} />
          {cancel.isError && (
            <Alert severity="error" sx={{ mt: 2 }}>
              {errorMessage(cancel.error)}
            </Alert>
          )}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setConfirmOpen(false)}>Keep appointment</Button>
          <Button color="error" variant="contained" disabled={cancel.isPending} onClick={() => cancel.mutate()}>
            {cancel.isPending ? 'Cancelling…' : 'Cancel appointment'}
          </Button>
        </DialogActions>
      </Dialog>
    </>
  )
}
