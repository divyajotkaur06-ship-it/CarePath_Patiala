import { zodResolver } from '@hookform/resolvers/zod'
import { Alert, Box, Button, Chip, Paper, Stack, TextField, Typography } from '@mui/material'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { PageHeader } from '../components/common'
import { useAuth } from '../hooks/useAuth'
import { authApi } from '../services/endpoints'
import { errorMessage } from '../utils/errors'
import { formatDate } from '../utils/format'

const profileSchema = z.object({
  full_name: z.string().trim().min(2, 'Enter your full name').max(120),
  phone: z
    .string()
    .trim()
    .refine((v) => v === '' || /^[0-9+\-\s()]{7,20}$/.test(v), 'Digits, spaces, + and - only'),
})
const passwordSchema = z
  .object({ current: z.string().min(1, 'Enter your current password'), next: z.string().min(8, 'At least 8 characters'), confirm: z.string() })
  .refine((v) => v.next === v.confirm, { path: ['confirm'], message: 'Passwords do not match' })

export function ProfilePage() {
  const { user, setUser, logout } = useAuth()
  const [saved, setSaved] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const [pwError, setPwError] = useState<unknown>(null)
  const profile = useForm<z.infer<typeof profileSchema>>({
    resolver: zodResolver(profileSchema),
    defaultValues: { full_name: user?.full_name ?? '', phone: user?.phone ?? '' },
  })
  const password = useForm<z.infer<typeof passwordSchema>>({ resolver: zodResolver(passwordSchema) })
  if (!user) return null

  const saveProfile = profile.handleSubmit(async (v) => {
    setSaved(false)
    setError(null)
    try {
      const body: { full_name: string; phone?: string | null } = { full_name: v.full_name }
      if (user.role === 'PATIENT') body.phone = v.phone || null
      setUser(await authApi.updateProfile(body))
      setSaved(true)
    } catch (e) {
      setError(e)
    }
  })

  const changePassword = password.handleSubmit(async (v) => {
    setPwError(null)
    try {
      await authApi.changePassword(v.current, v.next)
      await logout()
    } catch (e) {
      setPwError(e)
    }
  })

  return (
    <>
      <PageHeader title="Profile" subtitle="Your account details. We keep only what is needed to manage appointments." />
      <Box sx={{ display: 'grid', gap: 3, gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' }, alignItems: 'start' }}>
        <Paper variant="outlined" sx={{ p: 3 }}>
          <Typography variant="h4" component="h2" sx={{ mb: 2 }}>
            Account
          </Typography>
          <Stack spacing={1} sx={{ mb: 2 }}>
            <Typography variant="body2"><strong>Email:</strong> {user.email}</Typography>
            <Typography variant="body2"><strong>Member since:</strong> {formatDate(user.created_at)}</Typography>
            <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
              <Typography variant="body2"><strong>Role:</strong></Typography>
              <Chip size="small" label={user.role.replace('_', ' ').toLowerCase()} />
            </Stack>
            {user.hospitals.length > 0 && (
              <Typography variant="body2"><strong>Hospitals:</strong> {user.hospitals.map((h) => h.name).join(', ')}</Typography>
            )}
          </Stack>
          <Box component="form" onSubmit={saveProfile} noValidate>
            <Stack spacing={2}>
              {saved && <Alert severity="success">Profile saved.</Alert>}
              {error != null && <Alert severity="error">{errorMessage(error)}</Alert>}
              <TextField label="Full name" {...profile.register('full_name')} error={!!profile.formState.errors.full_name} helperText={profile.formState.errors.full_name?.message} />
              {user.role === 'PATIENT' && (
                <TextField label="Mobile number (optional)" type="tel" {...profile.register('phone')} error={!!profile.formState.errors.phone} helperText={profile.formState.errors.phone?.message} />
              )}
              <Box>
                <Button type="submit" variant="contained" disabled={profile.formState.isSubmitting}>Save changes</Button>
              </Box>
            </Stack>
          </Box>
        </Paper>
        <Paper variant="outlined" sx={{ p: 3 }}>
          <Typography variant="h4" component="h2" sx={{ mb: 2 }}>
            Change password
          </Typography>
          <Box component="form" onSubmit={changePassword} noValidate>
            <Stack spacing={2}>
              {pwError != null && <Alert severity="error">{errorMessage(pwError)}</Alert>}
              <TextField label="Current password" type="password" autoComplete="current-password" {...password.register('current')} error={!!password.formState.errors.current} helperText={password.formState.errors.current?.message} />
              <TextField label="New password" type="password" autoComplete="new-password" {...password.register('next')} error={!!password.formState.errors.next} helperText={password.formState.errors.next?.message} />
              <TextField label="Confirm new password" type="password" autoComplete="new-password" {...password.register('confirm')} error={!!password.formState.errors.confirm} helperText={password.formState.errors.confirm?.message} />
              <Typography variant="caption" color="text.secondary">Changing your password signs you out on all devices.</Typography>
              <Box>
                <Button type="submit" variant="outlined" disabled={password.formState.isSubmitting}>Update password</Button>
              </Box>
            </Stack>
          </Box>
        </Paper>
      </Box>
    </>
  )
}
