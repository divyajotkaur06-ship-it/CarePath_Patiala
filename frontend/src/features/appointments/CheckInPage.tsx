import HowToRegOutlinedIcon from '@mui/icons-material/HowToRegOutlined'
import { Alert, Box, Button, Paper, Stack, Typography } from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link as RouterLink, Navigate, useNavigate, useParams } from 'react-router'
import { DemoBadge, ErrorAlert, LoadingBlock, PageHeader } from '../../components/common'
import { appointmentApi } from '../../services/endpoints'
import { errorMessage } from '../../utils/errors'
import { formatCalendarDate, formatDate, formatTimeRange } from '../../utils/format'

export function CheckInPage() {
  const id = Number(useParams().appointmentId)
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const query = useQuery({ queryKey: ['appointments', 'detail', id], queryFn: () => appointmentApi.get(id) })
  const checkIn = useMutation({
    mutationFn: () => appointmentApi.checkIn(id),
    onSuccess: (status) => {
      queryClient.setQueryData(['queue', id], status)
      queryClient.invalidateQueries({ queryKey: ['appointments'] })
      navigate(`/appointments/${id}/queue`, { replace: true })
    },
  })

  if (query.isLoading) return <LoadingBlock rows={2} height={120} />
  if (query.isError || !query.data) return <ErrorAlert error={query.error} onRetry={() => query.refetch()} />
  const appt = query.data
  if (appt.token) return <Navigate to={`/appointments/${id}/queue`} replace />

  return (
    <Box sx={{ maxWidth: 640 }}>
      <PageHeader back={{ to: `/appointments/${id}`, label: 'Appointment' }} title="Same-day check-in" />
      <Paper variant="outlined" sx={{ p: { xs: 3, sm: 4 } }}>
        <Stack direction="row" spacing={1} sx={{ alignItems: 'center', mb: 1 }}>
          <Typography variant="h4" component="h2">
            {appt.specialty.name}
          </Typography>
          {appt.is_demo && <DemoBadge />}
        </Stack>
        <Typography>{appt.hospital.name}</Typography>
        <Typography color="text.secondary">
          {formatDate(appt.start_at)} · {formatTimeRange(appt.start_at, appt.end_at)} · Ref {appt.booking_reference}
        </Typography>

        {appt.check_in_state === 'OPEN' ? (
          <>
            <Typography variant="body2" sx={{ mt: 2 }}>
              Check in when you have arrived at the hospital. You will get a digital token and can follow the queue on your phone.
              Tokens are given in the order patients check in.
            </Typography>
            {checkIn.isError && (
              <Alert severity="error" sx={{ mt: 2 }}>
                {errorMessage(checkIn.error)}
              </Alert>
            )}
            <Button
              variant="contained"
              size="large"
              startIcon={<HowToRegOutlinedIcon />}
              sx={{ mt: 3 }}
              disabled={checkIn.isPending}
              onClick={() => checkIn.mutate()}
            >
              {checkIn.isPending ? 'Checking in…' : 'Check in and get my token'}
            </Button>
          </>
        ) : appt.check_in_state === 'NOT_YET' ? (
          <Alert severity="info" sx={{ mt: 2 }}>
            Check-in opens on <strong>{formatCalendarDate(appt.check_in_date)}</strong>, the day of your appointment. Tokens are not
            issued in advance.
          </Alert>
        ) : (
          <Alert severity="warning" sx={{ mt: 2 }}>
            Online check-in is not available for this appointment ({appt.status.toLowerCase().replace('_', ' ')}). Please speak to the
            hospital desk.
          </Alert>
        )}
        <Button component={RouterLink} to={`/appointments/${id}`} sx={{ mt: 2 }}>
          Back to appointment
        </Button>
      </Paper>
    </Box>
  )
}
