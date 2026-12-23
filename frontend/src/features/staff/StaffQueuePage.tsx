import CampaignOutlinedIcon from '@mui/icons-material/CampaignOutlined'
import { Alert, Box, Button, Paper, Stack, Table, TableBody, TableCell, TableHead, TableRow, TextField, Typography } from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { DemoBadge, EmptyState, ErrorAlert, LoadingBlock, PageHeader, TokenStatusChip } from '../../components/common'
import { staffApi } from '../../services/endpoints'
import type { StaffQueue } from '../../types/api'
import { errorMessage } from '../../utils/errors'
import { formatTime, todayKey } from '../../utils/format'
import { StaffHospitalPicker, useStaffHospital } from './useStaffHospital'

function QueueCard({ queue, hospitalId }: { queue: StaffQueue; hospitalId: number }) {
  const queryClient = useQueryClient()
  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ['staff', 'queues', hospitalId] })
    queryClient.invalidateQueries({ queryKey: ['staff', 'dashboard', hospitalId] })
  }
  const callNext = useMutation({ mutationFn: () => staffApi.callNext(queue.id), onSuccess: refresh })
  const complete = useMutation({ mutationFn: (tokenId: number) => staffApi.completeToken(tokenId), onSuccess: refresh })
  const skip = useMutation({ mutationFn: (tokenId: number) => staffApi.skipToken(tokenId), onSuccess: refresh })
  const current = queue.tokens.find((t) => t.status === 'CALLED')
  const error = callNext.error ?? complete.error ?? skip.error

  return (
    <Paper variant="outlined" sx={{ p: 2.5 }}>
      <Stack direction={{ xs: 'column', sm: 'row' }} sx={{ justifyContent: 'space-between', gap: 2, mb: 2 }}>
        <Box>
          <Typography variant="h4" component="h2">{queue.specialty.name}</Typography>
          <Typography variant="body2" color="text.secondary">
            {queue.doctor ? `Clinician: ${queue.doctor.full_name}` : 'Department queue'} · Waiting {queue.counts.WAITING} · Completed {queue.counts.COMPLETED}
          </Typography>
        </Box>
        <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
          {current ? (
            <>
              <Box sx={{ textAlign: 'right', mr: 1 }}>
                <Typography variant="caption" color="text.secondary">With clinician</Typography>
                <Typography sx={{ fontSize: '1.75rem', fontWeight: 800, lineHeight: 1 }}>{current.token_number}</Typography>
              </Box>
              <Button variant="contained" color="success" disabled={complete.isPending} onClick={() => complete.mutate(current.id)}>Complete</Button>
              <Button variant="outlined" disabled={skip.isPending} onClick={() => skip.mutate(current.id)}>Not present</Button>
            </>
          ) : (
            <Button
              variant="contained"
              startIcon={<CampaignOutlinedIcon />}
              disabled={!queue.is_today || queue.counts.WAITING === 0 || callNext.isPending}
              onClick={() => callNext.mutate()}
            >
              Call next token
            </Button>
          )}
        </Stack>
      </Stack>
      {error && <Alert severity="error" sx={{ mb: 2 }}>{errorMessage(error)}</Alert>}
      <Box sx={{ overflowX: 'auto' }}>
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Token</TableCell>
              <TableCell>Patient</TableCell>
              <TableCell>Reference</TableCell>
              <TableCell>Booked for</TableCell>
              <TableCell>Checked in</TableCell>
              <TableCell>Status</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {queue.tokens.map((t) => (
              <TableRow key={t.id} selected={t.status === 'CALLED'}>
                <TableCell sx={{ fontWeight: 700, fontSize: '1rem' }}>{t.token_number}</TableCell>
                <TableCell>{t.patient_name}</TableCell>
                <TableCell sx={{ fontFamily: 'monospace' }}>{t.booking_reference}</TableCell>
                <TableCell>{formatTime(t.slot_start_at)}</TableCell>
                <TableCell>{formatTime(t.checked_in_at)}</TableCell>
                <TableCell><Stack direction="row" spacing={0.5}><TokenStatusChip status={t.status} />{t.is_demo && <DemoBadge />}</Stack></TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Box>
    </Paper>
  )
}

export function StaffQueuePage() {
  const { hospitals, hospitalId, setHospitalId } = useStaffHospital()
  const [date, setDate] = useState(todayKey())
  const queues = useQuery({
    queryKey: ['staff', 'queues', hospitalId, date],
    queryFn: () => staffApi.queues(hospitalId!, date),
    enabled: !!hospitalId,
    refetchInterval: 15_000,
  })
  if (!hospitalId) return <EmptyState title="No hospital assigned" />

  return (
    <>
      <PageHeader
        title="Queue"
        subtitle="Tokens are issued in check-in order. Call the next token, then mark the consultation complete or the patient as not present."
        actions={<StaffHospitalPicker value={hospitalId} hospitals={hospitals} onChange={setHospitalId} />}
      />
      <TextField type="date" label="Date" value={date} onChange={(e) => setDate(e.target.value || todayKey())} sx={{ maxWidth: 220, mb: 3 }} slotProps={{ inputLabel: { shrink: true } }} />
      {date !== todayKey() && <Alert severity="info" sx={{ mb: 2 }}>Only today's queue can be advanced. Other dates are read-only.</Alert>}
      {queues.isLoading ? (
        <LoadingBlock rows={2} height={160} />
      ) : queues.isError ? (
        <ErrorAlert error={queues.error} onRetry={() => queues.refetch()} />
      ) : queues.data && queues.data.length > 0 ? (
        <Stack spacing={2}>
          {queues.data.map((q) => <QueueCard key={q.id} queue={q} hospitalId={hospitalId} />)}
        </Stack>
      ) : (
        <EmptyState title="No queue for this date" description="A queue opens when the first patient checks in for a department on that day." />
      )}
    </>
  )
}
