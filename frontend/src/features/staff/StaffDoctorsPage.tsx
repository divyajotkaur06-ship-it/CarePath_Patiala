import {
  Alert,
  Box,
  Button,
  Checkbox,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControlLabel,
  FormGroup,
  FormLabel,
  Paper,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { EmptyState, ErrorAlert, LoadingBlock, PageHeader } from '../../components/common'
import { directoryApi, staffApi } from '../../services/endpoints'
import type { Doctor } from '../../types/api'
import { errorMessage } from '../../utils/errors'
import { StaffHospitalPicker, useStaffHospital } from './useStaffHospital'

const EMPTY = { full_name: '', qualification: '', registration_number: '', specialty_ids: [] as number[] }

export function StaffDoctorsPage() {
  const { hospitals, hospitalId, setHospitalId } = useStaffHospital()
  const queryClient = useQueryClient()
  const [dialog, setDialog] = useState<{ mode: 'create' } | { mode: 'edit'; doctor: Doctor } | null>(null)
  const [form, setForm] = useState(EMPTY)
  const [notice, setNotice] = useState<string | null>(null)
  const hospital = useQuery({ queryKey: ['hospital', hospitalId], queryFn: () => directoryApi.hospital(hospitalId!), enabled: !!hospitalId })
  const doctors = useQuery({ queryKey: ['staff', 'doctors', hospitalId], queryFn: () => staffApi.doctors(hospitalId!), enabled: !!hospitalId })
  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ['staff'] })
    queryClient.invalidateQueries({ queryKey: ['hospital', hospitalId] })
    queryClient.invalidateQueries({ queryKey: ['doctors', hospitalId] })
  }
  const save = useMutation({
    mutationFn: async () => {
      const body = {
        full_name: form.full_name.trim(),
        qualification: form.qualification.trim() || null,
        registration_number: form.registration_number.trim() || null,
        specialty_ids: form.specialty_ids,
      }
      if (dialog?.mode === 'edit') return (await staffApi.updateDoctor(dialog.doctor.id, body)).doctor
      return staffApi.createDoctor({ hospital_id: hospitalId!, ...body })
    },
    onSuccess: () => {
      setDialog(null)
      refresh()
    },
  })
  const toggle = useMutation({
    mutationFn: (d: Doctor) => staffApi.updateDoctor(d.id, { is_active: !d.is_active }),
    onSuccess: (res) => {
      setNotice(res.doctor.is_active ? `${res.doctor.full_name} is active again.` : `${res.doctor.full_name} deactivated; ${res.blocked_future_slots} open future slot(s) were blocked.`)
      refresh()
    },
  })

  if (!hospitalId) return <EmptyState title="No hospital assigned" />
  const departments = hospital.data?.departments.filter((d) => d.is_bookable) ?? []
  const open = (d?: Doctor) => {
    save.reset()
    if (d) {
      setForm({ full_name: d.full_name, qualification: d.qualification ?? '', registration_number: d.registration_number ?? '', specialty_ids: d.specialties.map((s) => s.id) })
      setDialog({ mode: 'edit', doctor: d })
    } else {
      setForm(EMPTY)
      setDialog({ mode: 'create' })
    }
  }

  return (
    <>
      <PageHeader
        title="Doctors"
        subtitle="Add real clinicians who work at this hospital so patients can book doctor-specific slots. Profiles are visible to patients."
        actions={
          <>
            <StaffHospitalPicker value={hospitalId} hospitals={hospitals} onChange={setHospitalId} />
            <Button variant="contained" onClick={() => open()}>Add doctor</Button>
          </>
        }
      />
      <Alert severity="info" sx={{ mb: 2 }}>
        The hospital directory lists departments, not doctors. Only add clinicians you are authorised to publish, with accurate details.
        Leave fields you do not know empty.
      </Alert>
      {notice && <Alert severity="success" sx={{ mb: 2 }} onClose={() => setNotice(null)}>{notice}</Alert>}
      {toggle.isError && <Alert severity="error" sx={{ mb: 2 }}>{errorMessage(toggle.error)}</Alert>}
      {doctors.isLoading ? (
        <LoadingBlock rows={2} height={60} />
      ) : doctors.isError ? (
        <ErrorAlert error={doctors.error} onRetry={() => doctors.refetch()} />
      ) : doctors.data && doctors.data.length > 0 ? (
        <Paper variant="outlined" sx={{ overflowX: 'auto' }}>
          <Table>
            <TableHead>
              <TableRow>
                <TableCell>Name</TableCell>
                <TableCell>Qualification</TableCell>
                <TableCell>Departments</TableCell>
                <TableCell>Status</TableCell>
                <TableCell align="right">Actions</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {doctors.data.map((d) => (
                <TableRow key={d.id}>
                  <TableCell sx={{ fontWeight: 600 }}>{d.full_name}</TableCell>
                  <TableCell>{d.qualification ?? '—'}</TableCell>
                  <TableCell>{d.specialties.map((s) => s.name).join(', ')}</TableCell>
                  <TableCell><Chip size="small" color={d.is_active ? 'success' : 'default'} variant="outlined" label={d.is_active ? 'Active' : 'Inactive'} /></TableCell>
                  <TableCell align="right">
                    <Stack direction="row" spacing={1} sx={{ justifyContent: 'flex-end' }}>
                      <Button size="small" onClick={() => open(d)}>Edit</Button>
                      <Button size="small" color={d.is_active ? 'error' : 'primary'} onClick={() => toggle.mutate(d)}>{d.is_active ? 'Deactivate' : 'Activate'}</Button>
                    </Stack>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Paper>
      ) : (
        <EmptyState
          title="No doctor profiles yet"
          description="Patients can still book department-level slots; the hospital assigns a clinician."
          action={<Button variant="contained" onClick={() => open()}>Add doctor</Button>}
        />
      )}

      <Dialog open={!!dialog} onClose={() => setDialog(null)} fullWidth maxWidth="sm">
        <DialogTitle>{dialog?.mode === 'edit' ? 'Edit doctor' : 'Add doctor'}</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ mt: 1 }}>
            <TextField label="Full name" required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
            <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
              <TextField label="Qualification (optional)" value={form.qualification} onChange={(e) => setForm({ ...form, qualification: e.target.value })} />
              <TextField label="Registration no. (optional)" value={form.registration_number} onChange={(e) => setForm({ ...form, registration_number: e.target.value })} />
            </Stack>
            <Box>
              <FormLabel component="legend">Departments *</FormLabel>
              <FormGroup sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' } }}>
                {departments.map((dep) => (
                  <FormControlLabel
                    key={dep.id}
                    control={
                      <Checkbox
                        checked={form.specialty_ids.includes(dep.id)}
                        onChange={(e) =>
                          setForm({
                            ...form,
                            specialty_ids: e.target.checked ? [...form.specialty_ids, dep.id] : form.specialty_ids.filter((x) => x !== dep.id),
                          })
                        }
                      />
                    }
                    label={dep.name}
                  />
                ))}
              </FormGroup>
              <Typography variant="caption" color="text.secondary">Only departments listed for this hospital can be selected.</Typography>
            </Box>
            {save.isError && <Alert severity="error">{errorMessage(save.error)}</Alert>}
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDialog(null)}>Close</Button>
          <Button variant="contained" disabled={form.full_name.trim().length < 2 || form.specialty_ids.length === 0 || save.isPending} onClick={() => save.mutate()}>
            Save
          </Button>
        </DialogActions>
      </Dialog>
    </>
  )
}
