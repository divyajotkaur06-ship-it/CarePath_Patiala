import { Box, FormControl, InputLabel, MenuItem, Pagination, Paper, Select, Stack, Table, TableBody, TableCell, TableHead, TableRow, TextField, Typography } from '@mui/material'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { AppointmentStatusChip, DemoBadge, EmptyState, ErrorAlert, LoadingBlock, PageHeader, Section, TokenStatusChip } from '../../components/common'
import { adminApi } from '../../services/endpoints'
import type { AppointmentStatus } from '../../types/api'
import { formatDateTime, todayKey } from '../../utils/format'
import { HospitalAutocomplete } from './shared'

const STATUSES: AppointmentStatus[] = ['BOOKED', 'CHECKED_IN', 'IN_CONSULTATION', 'COMPLETED', 'CANCELLED', 'NO_SHOW']

export function AdminOperationsPage() {
  const [hospitalId, setHospitalId] = useState<number | null>(null)
  const [date, setDate] = useState('')
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const appts = useQuery({
    queryKey: ['admin', 'appointments', hospitalId, date, status, page],
    queryFn: () => adminApi.appointments({ hospital_id: hospitalId ?? undefined, date: date || undefined, status: status || undefined, page, page_size: 25 }),
    placeholderData: keepPreviousData,
  })
  const queues = useQuery({
    queryKey: ['admin', 'queues', hospitalId, date],
    queryFn: () => adminApi.queues(hospitalId!, date || todayKey()),
    enabled: !!hospitalId,
  })
  const pages = appts.data ? Math.max(1, Math.ceil(appts.data.total / 25)) : 1

  return (
    <>
      <PageHeader title="Operations" subtitle="Read-only oversight of appointments and queues. Symptom descriptions are never stored, so none are shown." />
      <Stack direction={{ xs: 'column', md: 'row' }} spacing={2} sx={{ mb: 3 }}>
        <HospitalAutocomplete value={hospitalId} onChange={(id) => { setHospitalId(id); setPage(1) }} label="Hospital (optional)" />
        <TextField type="date" label="Date" value={date} onChange={(e) => { setDate(e.target.value); setPage(1) }} sx={{ maxWidth: 200 }} slotProps={{ inputLabel: { shrink: true } }} />
        <FormControl sx={{ minWidth: 180 }}>
          <InputLabel id="s">Status</InputLabel>
          <Select labelId="s" label="Status" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }}>
            <MenuItem value="">Any</MenuItem>
            {STATUSES.map((s) => <MenuItem key={s} value={s}>{s.replace('_', ' ').toLowerCase()}</MenuItem>)}
          </Select>
        </FormControl>
      </Stack>
      <Section title={`Appointments${appts.data ? ` (${appts.data.total})` : ''}`}>
        {appts.isError ? <ErrorAlert error={appts.error} /> : !appts.data ? <LoadingBlock rows={4} height={40} /> : appts.data.total === 0 ? (
          <EmptyState title="No appointments match" />
        ) : (
          <>
            <Paper variant="outlined" sx={{ overflowX: 'auto' }}>
              <Table size="small">
                <TableHead>
                  <TableRow>
                    <TableCell>When</TableCell>
                    <TableCell>Reference</TableCell>
                    <TableCell>Hospital</TableCell>
                    <TableCell>Department</TableCell>
                    <TableCell>Patient</TableCell>
                    <TableCell>Status</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {appts.data.items.map((a) => (
                    <TableRow key={a.id}>
                      <TableCell sx={{ whiteSpace: 'nowrap' }}>{formatDateTime(a.start_at)}</TableCell>
                      <TableCell sx={{ fontFamily: 'monospace' }}>{a.booking_reference}</TableCell>
                      <TableCell>{a.hospital.name}</TableCell>
                      <TableCell>{a.specialty.name}</TableCell>
                      <TableCell>{a.patient_name}</TableCell>
                      <TableCell><Stack direction="row" spacing={0.5}><AppointmentStatusChip status={a.status} />{a.is_demo && <DemoBadge />}</Stack></TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </Paper>
            {pages > 1 && <Box sx={{ display: 'flex', justifyContent: 'center', mt: 2 }}><Pagination count={pages} page={page} onChange={(_, p) => setPage(p)} /></Box>}
          </>
        )}
      </Section>
      <Section title="Queue state">
        {!hospitalId ? (
          <Typography color="text.secondary">Select a hospital to inspect its queues for {date || 'today'}.</Typography>
        ) : queues.isLoading ? <LoadingBlock rows={2} height={60} /> : queues.data && queues.data.length > 0 ? (
          <Stack spacing={2}>
            {queues.data.map((q) => (
              <Paper key={q.id} variant="outlined" sx={{ p: 2 }}>
                <Typography variant="h6" component="h3">{q.specialty.name}{q.doctor ? ` · ${q.doctor.full_name}` : ''}</Typography>
                <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>Serving {q.now_serving ?? '—'} · waiting {q.counts.WAITING} · completed {q.counts.COMPLETED} · skipped {q.counts.SKIPPED}</Typography>
                <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1 }}>
                  {q.tokens.map((t) => <Stack key={t.id} direction="row" spacing={0.5} sx={{ alignItems: 'center' }}><strong>{t.token_number}</strong><TokenStatusChip status={t.status} /></Stack>)}
                </Box>
              </Paper>
            ))}
          </Stack>
        ) : (
          <EmptyState title="No queues for this date" />
        )}
      </Section>
    </>
  )
}
