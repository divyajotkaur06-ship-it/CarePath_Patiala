import HealthAndSafetyOutlinedIcon from '@mui/icons-material/HealthAndSafetyOutlined'
import LocalHospitalOutlinedIcon from '@mui/icons-material/LocalHospitalOutlined'
import { Alert, Box, Button, Paper, Stack, Typography } from '@mui/material'
import { useQuery } from '@tanstack/react-query'
import { Link as RouterLink } from 'react-router'
import { AppointmentStatusChip, DemoBadge, EmptyState, ErrorAlert, LoadingBlock, PageHeader, Section } from '../../components/common'
import { useAuth } from '../../hooks/useAuth'
import { appointmentApi } from '../../services/endpoints'
import { formatDate, formatTimeRange } from '../../utils/format'
import { AppointmentCard } from './AppointmentSummary'

export function PatientDashboardPage() {
  const { user } = useAuth()
  const upcoming = useQuery({ queryKey: ['appointments', 'upcoming'], queryFn: () => appointmentApi.mine('upcoming') })
  const next = upcoming.data?.[0]
  const withToken = upcoming.data?.find((a) => a.token && (a.status === 'CHECKED_IN' || a.status === 'IN_CONSULTATION'))

  return (
    <>
      <PageHeader title={`Hello, ${user?.full_name.split(' ')[0] ?? ''}`} subtitle="Your appointments, check-in and queue status in one place." />
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: '2fr 1fr' }, mb: 4 }}>
        <Paper variant="outlined" sx={{ p: 3 }}>
          <Typography variant="overline" color="primary">
            Next appointment
          </Typography>
          {upcoming.isLoading ? (
            <LoadingBlock rows={1} height={90} />
          ) : upcoming.isError ? (
            <ErrorAlert error={upcoming.error} onRetry={() => upcoming.refetch()} />
          ) : next ? (
            <Box>
              <Stack direction="row" spacing={1} sx={{ alignItems: 'center', flexWrap: 'wrap', rowGap: 1 }}>
                <Typography variant="h3" component="h2">
                  {next.specialty.name}
                </Typography>
                <AppointmentStatusChip status={next.status} />
                {next.is_demo && <DemoBadge />}
              </Stack>
              <Typography sx={{ mt: 0.5 }}>{next.hospital.name}</Typography>
              <Typography color="text.secondary">
                {formatDate(next.start_at)} · {formatTimeRange(next.start_at, next.end_at)}
              </Typography>
              <Stack direction="row" spacing={1} sx={{ mt: 2, flexWrap: 'wrap', rowGap: 1 }}>
                {next.check_in_state === 'OPEN' && (
                  <Button component={RouterLink} to={`/appointments/${next.id}/check-in`} variant="contained">
                    Check in now
                  </Button>
                )}
                {next.token && (
                  <Button component={RouterLink} to={`/appointments/${next.id}/queue`} variant="contained">
                    View my token
                  </Button>
                )}
                <Button component={RouterLink} to={`/appointments/${next.id}`} variant="outlined">
                  Appointment details
                </Button>
              </Stack>
              {next.check_in_state === 'NOT_YET' && (
                <Typography variant="body2" color="text.secondary" sx={{ mt: 1.5 }}>
                  Check-in opens on the day of the appointment.
                </Typography>
              )}
            </Box>
          ) : (
            <Box>
              <Typography variant="h4" component="p" sx={{ mt: 0.5 }}>
                No upcoming appointments
              </Typography>
              <Typography color="text.secondary" sx={{ mt: 0.5 }}>
                Start with health guidance or browse the hospital directory.
              </Typography>
            </Box>
          )}
        </Paper>
        <Stack spacing={2}>
          <Button component={RouterLink} to="/guidance" variant="contained" size="large" startIcon={<HealthAndSafetyOutlinedIcon />} sx={{ justifyContent: 'flex-start', py: 2 }}>
            Get health guidance
          </Button>
          <Button component={RouterLink} to="/hospitals" variant="outlined" size="large" startIcon={<LocalHospitalOutlinedIcon />} sx={{ justifyContent: 'flex-start', py: 2 }}>
            Find a hospital
          </Button>
          <Button component={RouterLink} to="/appointments" size="large" sx={{ justifyContent: 'flex-start' }}>
            All my appointments
          </Button>
        </Stack>
      </Box>

      {withToken && (
        <Alert severity="info" sx={{ mb: 4 }} action={<Button color="inherit" component={RouterLink} to={`/appointments/${withToken.id}/queue`}>Open</Button>}>
          You are checked in today at {withToken.hospital.name}. Your token number is <strong>{withToken.token?.token_number}</strong>.
        </Alert>
      )}

      <Section title="Upcoming appointments">
        {upcoming.data && upcoming.data.length > 0 ? (
          <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' } }}>
            {upcoming.data.map((a) => (
              <AppointmentCard key={a.id} appt={a} />
            ))}
          </Box>
        ) : (
          !upcoming.isLoading && <EmptyState title="Nothing scheduled" description="Booked appointments will appear here." />
        )}
      </Section>
    </>
  )
}
