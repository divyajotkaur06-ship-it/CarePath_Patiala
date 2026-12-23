import { Alert, Button, Chip, Paper, Stack, Switch, Table, TableBody, TableCell, TableHead, TableRow, TextField, Typography } from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { ErrorAlert, LoadingBlock, PageHeader } from '../../components/common'
import { adminApi } from '../../services/endpoints'
import { errorMessage } from '../../utils/errors'

export function AdminSpecialtiesPage() {
  const queryClient = useQueryClient()
  const [name, setName] = useState('')
  const list = useQuery({ queryKey: ['admin', 'specialties'], queryFn: adminApi.specialties })
  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ['admin', 'specialties'] })
    queryClient.invalidateQueries({ queryKey: ['specialties'] })
  }
  const create = useMutation({ mutationFn: () => adminApi.createSpecialty({ name: name.trim(), is_bookable: true }), onSuccess: () => { setName(''); refresh() } })
  const update = useMutation({
    mutationFn: (a: { id: number; body: { is_bookable?: boolean; is_active?: boolean } }) => adminApi.updateSpecialty(a.id, a.body),
    onSuccess: refresh,
  })

  return (
    <>
      <PageHeader
        title="Specialties"
        subtitle="Canonical departments derived from the workbook. The guidance engine can only recommend active, bookable specialties that at least one hospital lists."
      />
      <Paper variant="outlined" sx={{ p: 2, mb: 2 }}>
        <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} sx={{ alignItems: { sm: 'center' } }}>
          <TextField size="small" label="New specialty name" value={name} onChange={(e) => setName(e.target.value)} sx={{ maxWidth: 320 }} />
          <Button variant="outlined" disabled={name.trim().length < 2 || create.isPending} onClick={() => create.mutate()}>Add specialty</Button>
          <Typography variant="caption" color="text.secondary">New specialties are not used by symptom guidance until rules are added for them.</Typography>
        </Stack>
        {create.isError && <Alert severity="error" sx={{ mt: 2 }}>{errorMessage(create.error)}</Alert>}
      </Paper>
      {update.isError && <Alert severity="error" sx={{ mb: 2 }}>{errorMessage(update.error)}</Alert>}
      {list.isError ? <ErrorAlert error={list.error} /> : !list.data ? <LoadingBlock rows={6} height={36} /> : (
        <Paper variant="outlined" sx={{ overflowX: 'auto' }}>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Specialty</TableCell>
                <TableCell>Body system</TableCell>
                <TableCell align="right">Hospitals</TableCell>
                <TableCell>Source</TableCell>
                <TableCell>Bookable</TableCell>
                <TableCell>Active</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {list.data.map((s) => (
                <TableRow key={s.id}>
                  <TableCell>
                    <Typography variant="body2" sx={{ fontWeight: 600 }}>{s.name}</Typography>
                    <Typography variant="caption" color="text.secondary">{s.slug}</Typography>
                  </TableCell>
                  <TableCell>{s.body_system ?? '—'}</TableCell>
                  <TableCell align="right">{s.hospital_count}</TableCell>
                  <TableCell><Chip size="small" variant="outlined" label={s.source === 'ADMIN' ? 'Admin' : 'Taxonomy'} /></TableCell>
                  <TableCell><Switch size="small" checked={s.is_bookable} onChange={(e) => update.mutate({ id: s.id, body: { is_bookable: e.target.checked } })} slotProps={{ input: { 'aria-label': `${s.name} bookable` } }} /></TableCell>
                  <TableCell><Switch size="small" checked={s.is_active} onChange={(e) => update.mutate({ id: s.id, body: { is_active: e.target.checked } })} slotProps={{ input: { 'aria-label': `${s.name} active` } }} /></TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Paper>
      )}
    </>
  )
}
