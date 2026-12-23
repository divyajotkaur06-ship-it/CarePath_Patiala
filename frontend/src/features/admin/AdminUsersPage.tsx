import {
  Alert,
  Box,
  Button,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControl,
  InputLabel,
  MenuItem,
  Pagination,
  Paper,
  Select,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
} from '@mui/material'
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { ErrorAlert, LoadingBlock, PageHeader } from '../../components/common'
import { adminApi } from '../../services/endpoints'
import type { AdminUser, Role } from '../../types/api'
import { errorMessage } from '../../utils/errors'
import { HospitalMultiAutocomplete } from './shared'

const ROLE_LABEL: Record<Role, string> = { PATIENT: 'Patient', HOSPITAL_STAFF: 'Hospital staff', ADMIN: 'Admin' }

export function AdminUsersPage() {
  const queryClient = useQueryClient()
  const [role, setRole] = useState<Role | ''>('HOSPITAL_STAFF')
  const [q, setQ] = useState('')
  const [page, setPage] = useState(1)
  const [creating, setCreating] = useState(false)
  const [editing, setEditing] = useState<AdminUser | null>(null)
  const [form, setForm] = useState({ email: '', full_name: '', password: '', role: 'HOSPITAL_STAFF' as Role, hospital_ids: [] as number[] })
  const [assign, setAssign] = useState<number[]>([])
  const users = useQuery({
    queryKey: ['admin', 'users', role, q, page],
    queryFn: () => adminApi.users({ role, q, page, page_size: 25 }),
    placeholderData: keepPreviousData,
  })
  const refresh = () => queryClient.invalidateQueries({ queryKey: ['admin', 'users'] })
  const create = useMutation({ mutationFn: () => adminApi.createUser(form), onSuccess: () => { setCreating(false); refresh() } })
  const update = useMutation({
    mutationFn: (args: { id: number; body: Partial<{ is_active: boolean; hospital_ids: number[] }> }) => adminApi.updateUser(args.id, args.body),
    onSuccess: () => { setEditing(null); refresh() },
  })
  const pages = users.data ? Math.max(1, Math.ceil(users.data.total / 25)) : 1

  return (
    <>
      <PageHeader
        title="Staff & users"
        subtitle="Create hospital staff accounts and assign the hospitals they may manage. Patient accounts are shown with minimal details."
        actions={<Button variant="contained" onClick={() => { setForm({ email: '', full_name: '', password: '', role: 'HOSPITAL_STAFF', hospital_ids: [] }); create.reset(); setCreating(true) }}>New staff account</Button>}
      />
      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} sx={{ mb: 2 }}>
        <FormControl sx={{ minWidth: 200 }}>
          <InputLabel id="r">Role</InputLabel>
          <Select labelId="r" label="Role" value={role} onChange={(e) => { setRole(e.target.value as Role | ''); setPage(1) }}>
            <MenuItem value="">All roles</MenuItem>
            <MenuItem value="HOSPITAL_STAFF">Hospital staff</MenuItem>
            <MenuItem value="ADMIN">Admin</MenuItem>
            <MenuItem value="PATIENT">Patient</MenuItem>
          </Select>
        </FormControl>
        <TextField label="Search name or email" value={q} onChange={(e) => { setQ(e.target.value); setPage(1) }} sx={{ maxWidth: 320 }} />
      </Stack>
      {update.isError && <Alert severity="error" sx={{ mb: 2 }}>{errorMessage(update.error)}</Alert>}
      {users.isError ? <ErrorAlert error={users.error} /> : !users.data ? <LoadingBlock rows={4} height={40} /> : (
        <Paper variant="outlined" sx={{ overflowX: 'auto' }}>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Name</TableCell>
                <TableCell>Email</TableCell>
                <TableCell>Role</TableCell>
                <TableCell>Hospitals</TableCell>
                <TableCell>Status</TableCell>
                <TableCell align="right">Actions</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {users.data.items.map((u) => (
                <TableRow key={u.id}>
                  <TableCell sx={{ fontWeight: 600 }}>{u.full_name}</TableCell>
                  <TableCell>{u.email}</TableCell>
                  <TableCell>{ROLE_LABEL[u.role]}</TableCell>
                  <TableCell>{u.hospitals.map((h) => h.name).join(', ') || '—'}</TableCell>
                  <TableCell><Chip size="small" variant="outlined" color={u.is_active ? 'success' : 'default'} label={u.is_active ? 'Active' : 'Inactive'} /></TableCell>
                  <TableCell align="right">
                    <Stack direction="row" spacing={1} sx={{ justifyContent: 'flex-end' }}>
                      {u.role === 'HOSPITAL_STAFF' && <Button size="small" onClick={() => { setEditing(u); setAssign(u.hospitals.map((h) => h.id)); update.reset() }}>Hospitals</Button>}
                      <Button size="small" color={u.is_active ? 'error' : 'primary'} onClick={() => update.mutate({ id: u.id, body: { is_active: !u.is_active } })}>
                        {u.is_active ? 'Deactivate' : 'Activate'}
                      </Button>
                    </Stack>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Paper>
      )}
      {pages > 1 && <Box sx={{ display: 'flex', justifyContent: 'center', mt: 2 }}><Pagination count={pages} page={page} onChange={(_, p) => setPage(p)} /></Box>}

      <Dialog open={creating} onClose={() => setCreating(false)} fullWidth maxWidth="sm">
        <DialogTitle>New staff account</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ mt: 1 }}>
            <TextField label="Full name" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
            <TextField label="Email" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
            <TextField label="Temporary password" type="password" helperText="At least 8 characters. Share it securely; the user can change it in Profile." value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
            <FormControl>
              <InputLabel id="nr">Role</InputLabel>
              <Select labelId="nr" label="Role" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as Role })}>
                <MenuItem value="HOSPITAL_STAFF">Hospital staff</MenuItem>
                <MenuItem value="ADMIN">Admin</MenuItem>
              </Select>
            </FormControl>
            {form.role === 'HOSPITAL_STAFF' && <HospitalMultiAutocomplete value={form.hospital_ids} onChange={(ids) => setForm({ ...form, hospital_ids: ids })} />}
            {create.isError && <Alert severity="error">{errorMessage(create.error)}</Alert>}
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setCreating(false)}>Close</Button>
          <Button variant="contained" disabled={create.isPending} onClick={() => create.mutate()}>Create account</Button>
        </DialogActions>
      </Dialog>

      <Dialog open={!!editing} onClose={() => setEditing(null)} fullWidth maxWidth="sm">
        <DialogTitle>Hospitals for {editing?.full_name}</DialogTitle>
        <DialogContent>
          <Box sx={{ mt: 1 }}><HospitalMultiAutocomplete value={assign} onChange={setAssign} /></Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setEditing(null)}>Close</Button>
          <Button variant="contained" disabled={update.isPending} onClick={() => update.mutate({ id: editing!.id, body: { hospital_ids: assign } })}>Save</Button>
        </DialogActions>
      </Dialog>
    </>
  )
}
