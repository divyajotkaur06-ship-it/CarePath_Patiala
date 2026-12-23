import RefreshIcon from '@mui/icons-material/Refresh'
import { Alert, Box, Button, Paper, Stack, Typography } from '@mui/material'
import { useQuery } from '@tanstack/react-query'
import { Link as RouterLink, useParams } from 'react-router'
import { DemoBadge, ErrorAlert, LoadingBlock, PageHeader, TokenStatusChip } from '../../components/common'
import { appointmentApi } from '../../services/endpoints'
import { formatCalendarDate, formatTime, formatTimeRange } from '../../utils/format'

const REFRESH_MS = 15_000

export function QueuePage() {
  const id = Number(useParams().appointmentId)
  const query = useQuery({
    queryKey: ['queue', id],
    queryFn: () => appointmentApi.queueStatus(id),
    refetchInterval: (q) => (q.state.data && ['COMPLETED', 'SKIPPED'].includes(q.state.data.token_status) ? false : REFRESH_MS),
  })

  if (query.isLoading) return <LoadingBlock rows={2} height={160} />
  if (query.isError || !query.data) return <ErrorAlert error={query.error} onRetry={() => query.refetch()} />
  const s = query.data
  const called = s.token_status === 'CALLED'

  return (
    <Box sx={{ maxWidth: 720 }}>
      <PageHeader back={{ to: `/appointments/${id}`, label: 'Appointment' }} title="Your queue token" />
      <Paper
        variant="outlined"
        sx={{ p: { xs: 3, sm: 4 }, textAlign: 'center', borderColor: called ? 'warning.main' : 'divider', borderWidth: called ? 2 : 1 }}
        aria-live="polite"
      >
        <Typography variant="overline" color="text.secondary">
          Token number
        </Typography>
        <Typography sx={{ fontSize: { xs: '4.5rem', sm: '6rem' }, fontWeight: 800, lineHeight: 1, color: 'primary.main', fontVariantNumeric: 'tabular-nums' }}>
          {s.token_number}
        </Typography>
        <Stack direction="row" spacing={1} sx={{ justifyContent: 'center', mt: 1.5 }}>
          <TokenStatusChip status={s.token_status} />
          {s.is_demo && <DemoBadge />}
        </Stack>
        {called && (
          <Alert severity="warning" sx={{ mt: 2, textAlign: 'left' }}>
            <strong>It is your turn.</strong> Please go to the {s.queue.specialty.name} desk now.
          </Alert>
        )}
        <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 2, mt: 3 }}>
          <Box>
            <Typography variant="body2" color="text.secondary">Now serving</Typography>
            <Typography sx={{ fontSize: '1.75rem', fontWeight: 700 }}>{s.now_serving ?? '—'}</Typography>
          </Box>
          <Box>
            <Typography variant="body2" color="text.secondary">Ahead of you</Typography>
            <Typography sx={{ fontSize: '1.75rem', fontWeight: 700 }}>{s.token_status === 'WAITING' ? s.waiting_ahead : '—'}</Typography>
          </Box>
          <Box>
            <Typography variant="body2" color="text.secondary">Waiting in total</Typography>
            <Typography sx={{ fontSize: '1.75rem', fontWeight: 700 }}>{s.waiting_total}</Typography>
          </Box>
        </Box>
        <Typography variant="caption" color="text.secondary" component="p" sx={{ mt: 2 }}>
          Your position is shown, not an estimated waiting time: CarePath has no historical data to predict waits reliably.
        </Typography>
      </Paper>
      <Paper variant="outlined" sx={{ p: 2.5, mt: 2 }}>
        <Typography variant="h5" component="h2" sx={{ mb: 1 }}>
          {s.queue.specialty.name} · {s.queue.hospital.name}
        </Typography>
        <Typography variant="body2" color="text.secondary">
          {formatCalendarDate(s.queue.service_date)} · Appointment {formatTimeRange(s.slot_start_at, s.slot_end_at)} · Checked in at {formatTime(s.checked_in_at)}
        </Typography>
        {s.queue.doctor && <Typography variant="body2">Clinician: {s.queue.doctor.full_name}</Typography>}
        <Typography variant="body2" sx={{ mt: 0.5 }}>Booking reference: <strong>{s.booking_reference}</strong></Typography>
        <Stack direction="row" spacing={1} sx={{ mt: 2 }}>
          <Button startIcon={<RefreshIcon />} onClick={() => query.refetch()} disabled={query.isFetching}>
            Refresh
          </Button>
          <Button component={RouterLink} to="/dashboard">Dashboard</Button>
        </Stack>
        <Typography variant="caption" color="text.secondary">Updates automatically every 15 seconds.</Typography>
      </Paper>
    </Box>
  )
}
