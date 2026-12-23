import ArrowForwardIcon from '@mui/icons-material/ArrowForward'
import EmergencyOutlinedIcon from '@mui/icons-material/EmergencyOutlined'
import FactCheckOutlinedIcon from '@mui/icons-material/FactCheckOutlined'
import InfoOutlinedIcon from '@mui/icons-material/InfoOutlined'
import { Alert, Box, Button, Paper, Stack, Typography } from '@mui/material'
import { useQuery } from '@tanstack/react-query'
import { Link as RouterLink } from 'react-router'
import { homePathFor, useAuth } from '../hooks/useAuth'
import { directoryApi } from '../services/endpoints'

const STEPS = [
  { title: 'Describe symptoms', body: 'Write what you are experiencing in plain language. The text is not stored.' },
  { title: 'Safety check first', body: 'Urgent warning signs are screened before anything else and point you to emergency care.' },
  { title: 'Specialty guidance', body: 'A controlled rule set suggests which type of department may be appropriate, with its certainty.' },
  { title: 'Find matching hospitals', body: 'See hospitals from the Patiala directory that list that department.' },
  { title: 'Pick a slot and book', body: 'Choose an available department or doctor slot. Bookings are conflict-safe.' },
  { title: 'Check in, get a token', body: 'On the day, check in to receive a digital token and follow the queue.' },
]

export function HomePage() {
  const { user } = useAuth()
  const facets = useQuery({ queryKey: ['facets'], queryFn: directoryApi.facets })

  return (
    <Stack spacing={6}>
      <Box
        component="section"
        sx={{
          display: 'grid',
          gridTemplateColumns: { xs: '1fr', md: '1.3fr 1fr' },
          gap: { xs: 3, md: 5 },
          alignItems: 'center',
          pt: { md: 2 },
        }}
      >
        <Box>
          <Typography variant="overline" color="primary">
            Healthcare navigation for Patiala
          </Typography>
          <Typography variant="h1" sx={{ mt: 1, fontSize: { xs: '2rem', md: '2.6rem' } }}>
            Find the right care pathway in Patiala
          </Typography>
          <Typography color="text.secondary" sx={{ mt: 2, fontSize: '1.05rem', maxWidth: 560 }}>
            Describe your symptoms in plain language to get controlled guidance on which type of specialist to see. Then find
            hospitals in the Patiala directory that list that department, book an available slot and check in for a digital token.
          </Typography>
          <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5} sx={{ mt: 3 }}>
            <Button component={RouterLink} to="/guidance" variant="contained" size="large" endIcon={<ArrowForwardIcon />}>
              Describe symptoms
            </Button>
            <Button component={RouterLink} to="/hospitals" variant="outlined" size="large">
              Browse hospitals
            </Button>
            {user && (
              <Button component={RouterLink} to={homePathFor(user.role)} size="large">
                Go to my {user.role === 'PATIENT' ? 'dashboard' : 'workspace'}
              </Button>
            )}
          </Stack>
        </Box>
        <Paper variant="outlined" sx={{ p: 3, borderColor: 'error.light', bgcolor: '#fffafa' }}>
          <Stack direction="row" spacing={1.5} sx={{ alignItems: 'flex-start' }}>
            <EmergencyOutlinedIcon color="error" aria-hidden />
            <Box>
              <Typography variant="h5" component="h2" color="error.dark">
                Is it an emergency?
              </Typography>
              <Typography variant="body2" sx={{ mt: 0.75 }}>
                For severe difficulty breathing, chest pain, heavy bleeding, fainting, a seizure, stroke signs or thoughts of
                self-harm, do not use online booking.
              </Typography>
              <Stack direction="row" spacing={1} sx={{ mt: 1.5 }}>
                <Button href="tel:112" variant="contained" color="error" size="small">
                  Call 112
                </Button>
                <Button href="tel:108" variant="outlined" color="error" size="small">
                  Ambulance 108
                </Button>
              </Stack>
            </Box>
          </Stack>
        </Paper>
      </Box>

      <Box component="section" aria-labelledby="how">
        <Typography id="how" variant="h3" component="h2" sx={{ mb: 2 }}>
          How it works
        </Typography>
        <Box component="ol" sx={{ listStyle: 'none', p: 0, m: 0, display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr', md: 'repeat(3, 1fr)' } }}>
          {STEPS.map((step, i) => (
            <Paper component="li" key={step.title} variant="outlined" sx={{ p: 2.5 }}>
              <Box
                sx={{
                  width: 28, height: 28, borderRadius: '50%', bgcolor: 'primary.main', color: '#fff',
                  display: 'grid', placeItems: 'center', fontWeight: 700, fontSize: 14, mb: 1.5,
                }}
                aria-hidden
              >
                {i + 1}
              </Box>
              <Typography variant="h5" component="h3">
                {step.title}
              </Typography>
              <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
                {step.body}
              </Typography>
            </Paper>
          ))}
        </Box>
      </Box>

      <Box component="section" aria-labelledby="safety" sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' } }}>
        <Paper variant="outlined" sx={{ p: 3 }}>
          <Stack direction="row" spacing={1} sx={{ alignItems: 'center', mb: 1 }}>
            <InfoOutlinedIcon color="primary" aria-hidden />
            <Typography id="safety" variant="h4" component="h2">
              What the guidance is, and is not
            </Typography>
          </Stack>
          <Box component="ul" sx={{ pl: 2.5, m: 0, '& li': { mb: 0.75 } }}>
            <li>It suggests a type of department to consult. It is <strong>not a diagnosis</strong>.</li>
            <li>Emergency warning signs are checked first and always override routine booking.</li>
            <li>When your description is unclear, it says so and suggests a general clinical assessment.</li>
          </Box>
          <Button component={RouterLink} to="/safety" sx={{ mt: 1 }}>
            Read the safety notes
          </Button>
        </Paper>
        <Paper variant="outlined" sx={{ p: 3 }}>
          <Stack direction="row" spacing={1} sx={{ alignItems: 'center', mb: 1 }}>
            <FactCheckOutlinedIcon color="primary" aria-hidden />
            <Typography variant="h4" component="h2">
              About the hospital directory
            </Typography>
          </Stack>
          {facets.data ? (
            <Typography variant="body2" sx={{ mb: 1 }}>
              The directory currently lists <strong>{facets.data.total}</strong> hospitals and clinics in Patiala district (
              {facets.data.categories.Government} government, {facets.data.categories.Private} private
              {facets.data.categories.Unknown ? `, ${facets.data.categories.Unknown} with category not stated` : ''}), including
              entries in {facets.data.localities.map((l) => l.value).join(', ')}.
            </Typography>
          ) : (
            <Typography variant="body2" sx={{ mb: 1 }}>
              The directory lists hospitals and clinics in Patiala district.
            </Typography>
          )}
          <Typography variant="body2" color="text.secondary">
            Entries show the departments each hospital lists, its address and telephone. There are no ratings, fees, distances or
            doctor lists, because the source data does not contain them. A source link is shown only where one exists.
          </Typography>
          <Alert severity="info" sx={{ mt: 2 }} icon={false}>
            Online slots appear only where hospital staff have published them in this application.
          </Alert>
        </Paper>
      </Box>
    </Stack>
  )
}
