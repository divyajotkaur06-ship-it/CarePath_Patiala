import { Box, Button, Card, CardActionArea, CardContent, Stack, Typography } from '@mui/material'
import type { ReactNode } from 'react'
import { Link as RouterLink } from 'react-router'
import { AppointmentStatusChip, DemoBadge, NotListed, PhoneDisplay } from '../../components/common'
import type { Appointment } from '../../types/api'
import { formatDate, formatTimeRange } from '../../utils/format'

export function AppointmentFacts({ appt }: { appt: Appointment }) {
  const rows: { label: string; value: ReactNode }[] = [
    { label: 'Booking reference', value: <Box component="span" sx={{ fontFamily: 'monospace', fontWeight: 700, fontSize: '1rem' }}>{appt.booking_reference}</Box> },
    { label: 'Date', value: formatDate(appt.start_at) },
    { label: 'Time', value: formatTimeRange(appt.start_at, appt.end_at) },
    { label: 'Hospital', value: appt.hospital.name },
    { label: 'Department', value: appt.specialty.name },
    { label: 'Clinician', value: appt.doctor ? `${appt.doctor.full_name}${appt.doctor.qualification ? `, ${appt.doctor.qualification}` : ''}` : 'Assigned by the hospital' },
    { label: 'Address', value: appt.hospital.address ?? <NotListed>Not listed</NotListed> },
    {
      label: 'Telephone',
      value: <PhoneDisplay phone={appt.hospital.telephone} note={appt.hospital.telephone_note} label={`Call ${appt.hospital.name}`} />,
    },
  ]
  return (
    <Box component="dl" sx={{ m: 0, display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '160px 1fr' }, rowGap: 1.25, columnGap: 2 }}>
      {rows.map(({ label, value }) => (
        <Box key={label} sx={{ display: 'contents' }}>
          <Typography component="dt" variant="body2" color="text.secondary" sx={{ fontWeight: 600 }}>
            {label}
          </Typography>
          <Typography component="dd" variant="body2" sx={{ m: 0 }}>
            {value}
          </Typography>
        </Box>
      ))}
    </Box>
  )
}

export function AppointmentCard({ appt }: { appt: Appointment }) {
  return (
    <Card>
      <CardActionArea component={RouterLink} to={`/appointments/${appt.id}`}>
        <CardContent>
          <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'flex-start', gap: 1 }}>
            <Box sx={{ minWidth: 0 }}>
              <Typography variant="overline" color="text.secondary">
                {formatDate(appt.start_at)} · {formatTimeRange(appt.start_at, appt.end_at)}
              </Typography>
              <Typography variant="h5" component="h3">
                {appt.specialty.name}
              </Typography>
              <Typography variant="body2" color="text.secondary" noWrap>
                {appt.hospital.name}
              </Typography>
            </Box>
            <Stack spacing={0.75} sx={{ alignItems: 'flex-end', flexShrink: 0 }}>
              <AppointmentStatusChip status={appt.status} />
              {appt.is_demo && <DemoBadge />}
            </Stack>
          </Stack>
          {appt.token && (
            <Typography variant="body2" sx={{ mt: 1, fontWeight: 600, color: 'primary.main' }}>
              Token {appt.token.token_number}
            </Typography>
          )}
        </CardContent>
      </CardActionArea>
      {appt.check_in_state === 'OPEN' && (
        <Box sx={{ px: 2, pb: 2 }}>
          <Button component={RouterLink} to={`/appointments/${appt.id}/check-in`} variant="contained" size="small">
            Check in now
          </Button>
        </Box>
      )}
    </Card>
  )
}
