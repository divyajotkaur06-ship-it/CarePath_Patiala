import { zodResolver } from '@hookform/resolvers/zod'
import { Alert, Box, Button, Link, Stack, TextField, Typography } from '@mui/material'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link as RouterLink, Navigate, useLocation, useNavigate } from 'react-router'
import { z } from 'zod'
import { homePathFor, useAuth } from '../hooks/useAuth'
import { errorMessage, fieldErrors } from '../utils/errors'
import { AuthCard } from './LoginPage'

const schema = z
  .object({
    full_name: z.string().trim().min(2, 'Enter your full name').max(120),
    email: z.string().trim().min(1, 'Enter your email').email('Enter a valid email address'),
    phone: z
      .string()
      .trim()
      .max(20)
      .refine((v) => v === '' || /^[0-9+\-\s()]{7,20}$/.test(v), 'Digits, spaces, + and - only'),
    password: z.string().min(8, 'Use at least 8 characters').max(128),
    confirm: z.string(),
  })
  .refine((v) => v.password === v.confirm, { path: ['confirm'], message: 'Passwords do not match' })
type FormValues = z.infer<typeof schema>

export function RegisterPage() {
  const { user, register: registerUser } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const from = (location.state as { from?: string } | null)?.from
  const [serverError, setServerError] = useState<unknown>(null)
  const { register, handleSubmit, formState, setError } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { phone: '' },
  })

  if (user) return <Navigate to={homePathFor(user.role)} replace />

  const onSubmit = handleSubmit(async (v) => {
    setServerError(null)
    try {
      await registerUser({ full_name: v.full_name, email: v.email, password: v.password, phone: v.phone || null })
      navigate(from ?? '/dashboard', { replace: true })
    } catch (e) {
      const fields = fieldErrors(e)
      Object.entries(fields).forEach(([f, m]) => setError(f as keyof FormValues, { message: m }))
      if (!Object.keys(fields).length) setServerError(e)
    }
  })

  const err = formState.errors
  return (
    <AuthCard title="Create a patient account" subtitle="We only ask for what is needed to manage your appointments.">
      <Box component="form" onSubmit={onSubmit} noValidate>
        <Stack spacing={2}>
          {serverError != null && <Alert severity="error">{errorMessage(serverError)}</Alert>}
          <TextField label="Full name" autoComplete="name" {...register('full_name')} error={!!err.full_name} helperText={err.full_name?.message} />
          <TextField label="Email" type="email" autoComplete="email" {...register('email')} error={!!err.email} helperText={err.email?.message} />
          <TextField
            label="Mobile number (optional)"
            type="tel"
            autoComplete="tel"
            {...register('phone')}
            error={!!err.phone}
            helperText={err.phone?.message ?? 'Only used so the hospital can reach you about a booking.'}
          />
          <TextField
            label="Password"
            type="password"
            autoComplete="new-password"
            {...register('password')}
            error={!!err.password}
            helperText={err.password?.message ?? 'At least 8 characters.'}
          />
          <TextField label="Confirm password" type="password" autoComplete="new-password" {...register('confirm')} error={!!err.confirm} helperText={err.confirm?.message} />
          <Button type="submit" variant="contained" size="large" disabled={formState.isSubmitting}>
            {formState.isSubmitting ? 'Creating account…' : 'Create account'}
          </Button>
          <Typography variant="caption" color="text.secondary">
            We do not ask for medical history, government ID, insurance or payment details.
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Already registered?{' '}
            <Link component={RouterLink} to="/login" state={location.state}>
              Sign in
            </Link>
          </Typography>
        </Stack>
      </Box>
    </AuthCard>
  )
}
