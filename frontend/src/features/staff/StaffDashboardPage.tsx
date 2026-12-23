import { Box, Button, Paper, Stack, Table, TableBody, TableCell, TableHead, TableRow, Typography } from '@mui/material'
import { useQuery } from '@tanstack/react-query'
import { Link as RouterLink } from 'react-router'
import { AppointmentStatusChip, DemoBadge, EmptyState, ErrorAlert, LoadingBlock, PageHeader, Section, StatTile } from '../../components/common'
import { staffApi } from '../../services/endpoints'
import { formatCalendarDate, formatTimeRange } from '../../utils/format'
import { StaffHospitalPicker, useStaffHospital } from './useStaffHospital'

export function StaffDashboardPage() {
  const { hospitals, hospitalId, hospital, setHospitalId } = useStaffHospital()
  const dash = useQuery({
    queryKey: ['staff', 'dashboard', hospitalId],
    queryFn: () => staffApi.dashboard(hospitalId!),
    enabled: !!hospitalId,
    refetchInterval: 30_000,
  })
  const appts = useQuery({ queryKey: ['staff', 'appointments', hospitalId, 'today'], queryFn: () => staffApi.appointments(hospitalId!), enabled: !!hospitalId })

  if (!hospitalId) {
    return <EmptyState title="No hospital assigned" description="Ask an administrator to assign your account to a hospital." />
  }
  const d = dash.data
  return (
    <>
      <PageHeader
        overline="Hospital staff"
        title={hospital?.name ?? 'Hospital'}
        subtitle={d ? `Today, ${formatCalendarDate(d.date)}. Figures are drawn from appointments and queues recorded in this application.` : undefined}
        actions={<StaffHospitalPicker value={hospitalId} hospitals={hospitals} onChange={setHospitalId} />}
      />
      {dash.isError && <ErrorAlert error={dash.error} onRetry={() => dash.refetch()} />}
      {!d ? (
        <LoadingBlock rows={2} height={90} />
      ) : (
        <>
          <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr 1fr', md: 'repeat(4, 1fr)' }, mb: 4 }}>
            <StatTile label="Appointments today" value={d.appointments_total} />
            <StatTile label="Checked in today" value={d.checked_in_total} />
            <StatTile label="Waiting now" value={d.waiting_now} />
            <StatTile label="Active doctor profiles" value={d.active_doctors} />
          </Box>

          <Section title="Queues today" action={<Button component={RouterLink} to="/staff/queue">Manage queue</Button>}>
            {d.queues.length === 0 ? (
              <EmptyState title="No one has checked in yet" description="Queues start when the first patient checks in for a department today." />
            ) : (
              <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: 'repeat(3, 1fr)' } }}>
                {d.queues.map((q) => (
                  <Paper key={q.id} variant="outlined" sx={{ p: 2 }}>
                    <Typography variant="h5" component="h3">{q.specialty.name}</Typography>
                    <Typography variant="body2" color="text.secondary">{q.doctor ? q.doctor.full_name : 'Department queue'}</Typography>
                    <Stack direction="row" spacing={3} sx={{ mt: 1.5 }}>
                      <Box><Typography variant="caption" color="text.secondary">Serving</Typography><Typography variant="h4" component="p">{q.now_serving ?? '—'}</Typography></Box>
                      <Box><Typography variant="caption" color="text.secondary">Next</Typography><Typography variant="h4" component="p">{q.next_token ?? '—'}</Typography></Box>
                      <Box><Typography variant="caption" color="text.secondary">Waiting</Typography><Typography variant="h4" component="p">{q.waiting}</Typography></Box>
                    </Stack>
                  </Paper>
                ))}
              </Box>
            )}
          </Section>

          <Section title="Today's appointments" action={<Button component={RouterLink} to="/staff/appointments">Open list</Button>}>
            {appts.data && appts.data.length > 0 ? (
              <Paper variant="outlined" sx={{ overflowX: 'auto' }}>
                <Table size="small">
                  <TableHead>
                    <TableRow>
                      <TableCell>Time</TableCell>
                      <TableCell>Patient</TableCell>
                      <TableCell>Department</TableCell>
                      <TableCell>Status</TableCell>
                      <TableCell>Token</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {appts.data.map((a) => (
                      <TableRow key={a.id}>
                        <TableCell sx={{ whiteSpace: 'nowrap' }}>{formatTimeRange(a.start_at, a.end_at)}</TableCell>
                        <TableCell>{a.patient_name}</TableCell>
                        <TableCell>{a.specialty.name}{a.doctor ? ` · ${a.doctor.full_name}` : ''}</TableCell>
                        <TableCell><Stack direction="row" spacing={0.5}><AppointmentStatusChip status={a.status} />{a.is_demo && <DemoBadge />}</Stack></TableCell>
                        <TableCell>{a.token?.token_number ?? '—'}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </Paper>
            ) : (
              <EmptyState title="No appointments today" />
            )}
          </Section>

          <Section title="Next 7 days: published availability" action={<Button component={RouterLink} to="/staff/slots">Manage availability</Button>}>
            {d.next_7_days_schedule.length === 0 ? (
              <EmptyState title="No slots published" description="Publish department or doctor slots so patients can book online." action={<Button component={RouterLink} to="/staff/slots" variant="contained">Publish slots</Button>} />
            ) : (
              <Paper variant="outlined" sx={{ overflowX: 'auto' }}>
                <Table size="small">
                  <TableHead>
                    <TableRow>
                      <TableCell>Department</TableCell>
                      <TableCell align="right">Open</TableCell>
                      <TableCell align="right">Booked</TableCell>
                      <TableCell align="right">Blocked</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {d.next_7_days_schedule.map((r) => (
                      <TableRow key={r.specialty_id}>
                        <TableCell>{r.specialty_name}</TableCell>
                        <TableCell align="right">{r.AVAILABLE}</TableCell>
                        <TableCell align="right">{r.BOOKED}</TableCell>
                        <TableCell align="right">{r.BLOCKED}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </Paper>
            )}
          </Section>
        </>
      )}
    </>
  )
}
