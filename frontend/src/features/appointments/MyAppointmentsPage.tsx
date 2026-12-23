import { Box, Button, Tab, Tabs } from '@mui/material'
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link as RouterLink } from 'react-router'
import { EmptyState, ErrorAlert, LoadingBlock, PageHeader } from '../../components/common'
import { appointmentApi } from '../../services/endpoints'
import { AppointmentCard } from './AppointmentSummary'

export function MyAppointmentsPage() {
  const [scope, setScope] = useState<'upcoming' | 'past'>('upcoming')
  const query = useQuery({ queryKey: ['appointments', scope], queryFn: () => appointmentApi.mine(scope) })

  return (
    <>
      <PageHeader
        title="My appointments"
        actions={
          <Button component={RouterLink} to="/guidance" variant="contained">
            New appointment
          </Button>
        }
      />
      <Tabs value={scope} onChange={(_, v) => setScope(v)} sx={{ mb: 2, borderBottom: 1, borderColor: 'divider' }}>
        <Tab value="upcoming" label="Upcoming" />
        <Tab value="past" label="Past & cancelled" />
      </Tabs>
      {query.isLoading ? (
        <LoadingBlock rows={3} height={110} />
      ) : query.isError ? (
        <ErrorAlert error={query.error} onRetry={() => query.refetch()} />
      ) : query.data && query.data.length > 0 ? (
        <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' } }}>
          {query.data.map((a) => (
            <AppointmentCard key={a.id} appt={a} />
          ))}
        </Box>
      ) : (
        <EmptyState
          title={scope === 'upcoming' ? 'No upcoming appointments' : 'No past appointments'}
          description={scope === 'upcoming' ? 'Use health guidance or the hospital directory to book an available slot.' : undefined}
          action={scope === 'upcoming' ? <Button component={RouterLink} to="/hospitals">Browse hospitals</Button> : undefined}
        />
      )}
    </>
  )
}
