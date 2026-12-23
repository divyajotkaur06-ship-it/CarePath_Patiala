import {
  Alert,
  Box,
  Button,
  Chip,
  FormControl,
  FormControlLabel,
  InputLabel,
  MenuItem,
  Paper,
  Select,
  Stack,
  Switch,
  Table,
  TableBody,
  TableCell,
  TableRow,
  TextField,
  Typography,
} from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useParams } from 'react-router'
import { ErrorAlert, LoadingBlock, PageHeader, Section } from '../../components/common'
import { adminApi } from '../../services/endpoints'
import type { HospitalCategory, HospitalDetail } from '../../types/api'
import { errorMessage } from '../../utils/errors'
import { formatDateTime } from '../../utils/format'

function EditForm({ h }: { h: HospitalDetail }) {
  const queryClient = useQueryClient()
  const [form, setForm] = useState({
    name: h.name, category: h.category, address: h.address ?? '', locality: h.locality ?? '', pincode: h.pincode ?? '',
    telephone: h.telephone ?? '', verification_source_url: h.verification_source_url ?? '', is_active: h.is_active,
  })
  const save = useMutation({
    mutationFn: () =>
      adminApi.updateHospital(h.id, {
        ...form,
        address: form.address || null, locality: form.locality || null, pincode: form.pincode || null,
        telephone: form.telephone || null, verification_source_url: form.verification_source_url || null,
      }),
    onSuccess: (d) => {
      queryClient.setQueryData(['admin', 'hospital', h.id], d)
      queryClient.invalidateQueries({ queryKey: ['admin', 'hospitals'] })
    },
  })
  return (
    <Paper variant="outlined" sx={{ p: 2.5 }}>
      <Stack spacing={2}>
        {save.isSuccess && <Alert severity="success">Saved. Future imports will not overwrite this hospital's fields.</Alert>}
        {save.isError && <Alert severity="error">{errorMessage(save.error)}</Alert>}
        <TextField label="Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
          <FormControl fullWidth>
            <InputLabel id="cat">Category</InputLabel>
            <Select labelId="cat" label="Category" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value as HospitalCategory })}>
              <MenuItem value="Government">Government</MenuItem>
              <MenuItem value="Private">Private</MenuItem>
              <MenuItem value="Unknown">Unknown</MenuItem>
            </Select>
          </FormControl>
          <TextField label="Locality" value={form.locality} onChange={(e) => setForm({ ...form, locality: e.target.value })} />
          <TextField label="PIN code" value={form.pincode} onChange={(e) => setForm({ ...form, pincode: e.target.value })} />
        </Stack>
        <TextField label="Address" multiline value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} />
        <TextField label="Telephone" value={form.telephone} onChange={(e) => setForm({ ...form, telephone: e.target.value })} />
        <TextField label="Source URL (http/https only)" value={form.verification_source_url} onChange={(e) => setForm({ ...form, verification_source_url: e.target.value })} />
        <FormControlLabel control={<Switch checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />} label="Active (visible in the directory)" />
        <Box><Button variant="contained" disabled={save.isPending} onClick={() => save.mutate()}>Save changes</Button></Box>
      </Stack>
    </Paper>
  )
}

export function AdminHospitalEditPage() {
  const id = Number(useParams().hospitalId)
  const queryClient = useQueryClient()
  const [addSpec, setAddSpec] = useState('')
  const hospital = useQuery({ queryKey: ['admin', 'hospital', id], queryFn: () => adminApi.hospital(id) })
  const source = useQuery({ queryKey: ['admin', 'source', id], queryFn: () => adminApi.sourceRecord(id) })
  const specialties = useQuery({ queryKey: ['admin', 'specialties'], queryFn: adminApi.specialties })
  const link = useMutation({
    mutationFn: () => adminApi.linkSpecialty(id, Number(addSpec)),
    onSuccess: (d) => { queryClient.setQueryData(['admin', 'hospital', id], d); setAddSpec('') },
  })
  const unlink = useMutation({
    mutationFn: (specId: number) => adminApi.unlinkSpecialty(id, specId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['admin', 'hospital', id] }),
  })

  if (hospital.isLoading) return <LoadingBlock rows={3} height={100} />
  if (hospital.isError || !hospital.data) return <ErrorAlert error={hospital.error} />
  const h = hospital.data
  const linked = new Set(h.departments.map((d) => d.id))

  return (
    <>
      <PageHeader back={{ to: '/admin/hospitals', label: 'Hospitals' }} title={h.name}
        subtitle={h.manually_edited_at ? `Edited by an administrator on ${formatDateTime(h.manually_edited_at)}` : `Imported from ${h.source_file ?? 'workbook'}, row ${h.source_row ?? '?'}`} />
      <Box sx={{ display: 'grid', gap: 3, gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' }, alignItems: 'start' }}>
        <Section title="Directory fields"><EditForm key={`${h.id}:${h.manually_edited_at ?? "source"}`} h={h} /></Section>
        <Box>
          <Section title="Departments">
            <Paper variant="outlined" sx={{ p: 2 }}>
              <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1, mb: 2 }}>
                {h.departments.map((d) => (
                  <Chip key={d.id} label={`${d.name}${d.link_source === 'ADMIN' ? ' (admin)' : ''}`} onDelete={() => unlink.mutate(d.id)} variant={d.link_source === 'ADMIN' ? 'filled' : 'outlined'} />
                ))}
                {h.departments.length === 0 && <Typography variant="body2" color="text.secondary">No departments linked.</Typography>}
              </Box>
              <Stack direction="row" spacing={1}>
                <FormControl fullWidth size="small">
                  <InputLabel id="add">Add department</InputLabel>
                  <Select labelId="add" label="Add department" value={addSpec} onChange={(e) => setAddSpec(String(e.target.value))}>
                    {specialties.data?.filter((s) => !linked.has(s.id) && s.is_active).map((s) => <MenuItem key={s.id} value={String(s.id)}>{s.name}</MenuItem>)}
                  </Select>
                </FormControl>
                <Button variant="outlined" disabled={!addSpec || link.isPending} onClick={() => link.mutate()}>Add</Button>
              </Stack>
              {(link.isError || unlink.isError) && <Alert severity="error" sx={{ mt: 2 }}>{errorMessage(link.error ?? unlink.error)}</Alert>}
            </Paper>
          </Section>
          <Section title="Original source record">
            <Paper variant="outlined" sx={{ overflowX: 'auto' }}>
              {source.data?.raw_record ? (
                <Table size="small">
                  <TableBody>
                    {Object.entries(source.data.raw_record).map(([k, v]) => (
                      <TableRow key={k}>
                        <TableCell sx={{ fontWeight: 600, width: 180 }}>{k}</TableCell>
                        <TableCell sx={{ whiteSpace: 'pre-wrap', fontFamily: 'monospace', fontSize: 13 }}>{v ? `${v.value}` : '∅'}</TableCell>
                        <TableCell sx={{ color: 'text.secondary', fontSize: 12 }}>{v?.type ?? 'empty'}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              ) : (
                <Typography sx={{ p: 2 }} color="text.secondary">No source record.</Typography>
              )}
            </Paper>
          </Section>
          {h.data_notes.length > 0 && (
            <Alert severity="warning">
              {h.data_notes.map((n) => <div key={n.code + n.message}>{n.message}</div>)}
            </Alert>
          )}
        </Box>
      </Box>
    </>
  )
}
