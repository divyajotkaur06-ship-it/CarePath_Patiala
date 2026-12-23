import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutlineOutlined'
import { Alert, Box, Button, Paper, Stack, Typography } from '@mui/material'
import { useQuery } from '@tanstack/react-query'
import { Link as RouterLink, useParams } from 'react-router'
import { AppointmentStatusChip, DemoBadge, ErrorAlert, LoadingBlock } from '../../components/common'
import { appointmentApi } from '../../services/endpoints'
import { formatCalendarDate } from '../../utils/format'
import { AppointmentFacts } from './AppointmentSummary'

export function BookingConfirmationPage() {
  const id = Number(useParams().appointmentId)
  const query = useQuery({ queryKey: ['appointments', 'detail', id], queryFn: () => appointmentApi.get(id) })
  if (query.isLoading) return <LoadingBlock rows={2} height={140} />
  if (query.isError || !query.data) return <ErrorAlert error={query.error} onRetry={() => query.refetch()} />
  const appt = query.data

  return (
    <Box sx={{ maxWidth: 760, mx: 'auto' }}>
      <Paper variant="outlined" sx={{ p: { xs: 3, sm: 4 } }}>
        <Stack direction="row" spacing={1.5} sx={{ alignItems: 'center', mb: 1 }}>
          <CheckCircleOutlineIcon color="success" sx={{ fontSize: 36 }} aria-hidden />
          <Typography variant="h2" component="h1">
            Appointment booked
          </Typography>
        </Stack>
        <Stack direction="row" spacing={1} sx={{ mb: 3, flexWrap: 'wrap', rowGap: 1 }}>
          <AppointmentStatusChip status={appt.status} />
          {appt.is_demo && <DemoBadge />}
        </Stack>
        {appt.is_demo && (
          <Alert severity="warning" sx={{ mb: 3 }}>
            This is a development demo booking against demo availability. The hospital has not received it.
          </Alert>
        )}
        <AppointmentFacts appt={appt} />
        <Alert severity="info" sx={{ mt: 3 }}>
          <strong>On the day ({formatCalendarDate(appt.check_in_date)}):</strong> check in from “My appointments” when you arrive to
          receive your digital queue token. Bring your booking reference.
        </Alert>
        <Typography variant="body2" color="text.secondary" sx={{ mt: 2 }}>
          {appt.cancellation_policy}
        </Typography>
        <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5} sx={{ mt: 3 }}>
          <Button component={RouterLink} to={`/appointments/${appt.id}`} variant="contained">
            View appointment
          </Button>
          <Button component={RouterLink} to="/appointments" variant="outlined">
            All my appointments
          </Button>
        </Stack>
      </Paper>
    </Box>
  )
}
