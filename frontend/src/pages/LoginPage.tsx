import { zodResolver } from '@hookform/resolvers/zod'
import { Alert, Box, Button, Link, Paper, Stack, TextField, Typography } from '@mui/material'
import { useState, type ReactNode } from 'react'
import { useForm } from 'react-hook-form'
import { Link as RouterLink, Navigate, useLocation, useNavigate } from 'react-router'
import { z } from 'zod'
import { homePathFor, useAuth } from '../hooks/useAuth'
import { errorMessage } from '../utils/errors'

const schema = z.object({
  email: z.string().trim().min(1, 'Enter your email').email('Enter a valid email address'),
  password: z.string().min(1, 'Enter your password'),
})
type FormValues = z.infer<typeof schema>

export function AuthCard({ title, subtitle, children }: { title: string; subtitle?: string; children: ReactNode }) {
  return (
    <Box sx={{ display: 'grid', placeItems: 'center', py: { xs: 1, md: 4 } }}>
      <Paper variant="outlined" sx={{ p: { xs: 3, sm: 4 }, width: '100%', maxWidth: 440 }}>
        <Typography variant="h2" component="h1" sx={{ fontSize: '1.6rem' }}>
          {title}
        </Typography>
        {subtitle && (
          <Typography color="text.secondary" sx={{ mt: 0.5, mb: 3 }}>
            {subtitle}
          </Typography>
        )}
        {children}
      </Paper>
    </Box>
  )
}

export function LoginPage() {
  const { user, login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const from = (location.state as { from?: string } | null)?.from
  const [serverError, setServerError] = useState<unknown>(null)
  const { register, handleSubmit, formState } = useForm<FormValues>({ resolver: zodResolver(schema) })

  if (user) return <Navigate to={from ?? homePathFor(user.role)} replace />

  const onSubmit = handleSubmit(async (values) => {
    setServerError(null)
    try {
      const me = await login(values.email, values.password)
      navigate(from && me.role === 'PATIENT' ? from : homePathFor(me.role), { replace: true })
    } catch (e) {
      setServerError(e)
    }
  })

  return (
    <AuthCard title="Sign in" subtitle="Access your appointments, check-in and queue status.">
      <Box component="form" onSubmit={onSubmit} noValidate>
        <Stack spacing={2}>
          {serverError != null && <Alert severity="error">{errorMessage(serverError)}</Alert>}
          <TextField
            label="Email"
            type="email"
            autoComplete="email"
            autoFocus
            {...register('email')}
            error={!!formState.errors.email}
            helperText={formState.errors.email?.message}
          />
          <TextField
            label="Password"
            type="password"
            autoComplete="current-password"
            {...register('password')}
            error={!!formState.errors.password}
            helperText={formState.errors.password?.message}
          />
          <Button type="submit" variant="contained" size="large" disabled={formState.isSubmitting}>
            {formState.isSubmitting ? 'Signing in…' : 'Sign in'}
          </Button>
          <Typography variant="body2" color="text.secondary">
            New here?{' '}
            <Link component={RouterLink} to="/register" state={location.state}>
              Create a patient account
            </Link>
          </Typography>
        </Stack>
      </Box>
    </AuthCard>
  )
}
