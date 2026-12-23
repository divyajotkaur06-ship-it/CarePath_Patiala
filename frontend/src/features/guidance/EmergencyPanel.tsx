import CallIcon from '@mui/icons-material/Call'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import WarningAmberRoundedIcon from '@mui/icons-material/WarningAmberRounded'
import { Accordion, AccordionDetails, AccordionSummary, Box, Button, Paper, Stack, Typography } from '@mui/material'
import { PhoneDisplay } from '../../components/common'
import type { GuidanceResult } from '../../types/api'

/**
 * Shown when the deterministic red-flag screen triggers. There is intentionally NO
 * "book appointment" action here: emergency contact is the only primary action.
 */
export function EmergencyPanel({ result }: { result: GuidanceResult }) {
  return (
    <Stack spacing={3} data-testid="emergency-panel">
      <Paper
        role="alert"
        sx={{ p: { xs: 2.5, sm: 4 }, bgcolor: '#b42318', color: '#fff', borderRadius: 3 }}
      >
        <Stack direction="row" spacing={2} sx={{ alignItems: 'flex-start' }}>
          <WarningAmberRoundedIcon sx={{ fontSize: 44, flexShrink: 0 }} aria-hidden />
          <Box>
            <Typography variant="h2" component="h1" sx={{ color: '#fff', fontSize: { xs: '1.5rem', sm: '1.9rem' } }}>
              Seek urgent medical care now
            </Typography>
            <Typography sx={{ mt: 1, fontSize: '1.05rem', color: '#fff' }}>{result.message}</Typography>
            <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1.5} sx={{ mt: 2.5 }}>
              {result.emergency_numbers.map((n) => (
                <Button
                  key={n.number}
                  href={`tel:${n.number}`}
                  variant="contained"
                  size="large"
                  startIcon={<CallIcon />}
                  sx={{ bgcolor: '#fff', color: '#8a1a12', '&:hover': { bgcolor: '#fdecea' }, justifyContent: 'flex-start' }}
                >
                  <Box sx={{ textAlign: 'left' }}>
                    <Box sx={{ fontSize: '1.25rem', fontWeight: 800, lineHeight: 1.1 }}>{n.number}</Box>
                    <Box sx={{ fontSize: '0.75rem', fontWeight: 500 }}>{n.label}</Box>
                  </Box>
                </Button>
              ))}
            </Stack>
          </Box>
        </Stack>
      </Paper>

      <Paper variant="outlined" sx={{ p: 3 }}>
        <Typography variant="h4" component="h2">
          Why this warning was shown
        </Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5, mb: 1.5 }}>
          Your description mentioned warning signs that should be assessed urgently. This is a safety check, not a diagnosis.
        </Typography>
        <Box component="ul" sx={{ m: 0, pl: 2.5 }}>
          {result.red_flags.map((f) => (
            <li key={f.code}>
              <Typography variant="body2">
                <strong>{f.label}</strong> <Box component="span" sx={{ color: 'text.secondary' }}>(you mentioned “{f.matched_phrase}”)</Box>
              </Typography>
            </li>
          ))}
        </Box>
      </Paper>

      {result.emergency_hospitals.length > 0 && (
        <Accordion variant="outlined" disableGutters>
          <AccordionSummary expandIcon={<ExpandMoreIcon />}>
            <Box>
              <Typography variant="h5" component="h2">
                Hospitals in the directory that list emergency services ({result.emergency_hospitals.length})
              </Typography>
              <Typography variant="body2" color="text.secondary">
                For information only. Calling 112 or 108 is the fastest way to get help. Availability is not known to CarePath.
              </Typography>
            </Box>
          </AccordionSummary>
          <AccordionDetails>
            <Stack divider={<Box sx={{ borderTop: 1, borderColor: 'divider' }} />} spacing={1.5}>
              {result.emergency_hospitals.map((h) => (
                <Stack key={h.id} direction={{ xs: 'column', sm: 'row' }} sx={{ justifyContent: 'space-between', gap: 1 }}>
                  <Box>
                    <Typography sx={{ fontWeight: 600 }}>{h.name}</Typography>
                    <Typography variant="body2" color="text.secondary">
                      {h.address ?? 'Address not listed'}
                    </Typography>
                  </Box>
                  <Box sx={{ flexShrink: 0, maxWidth: { sm: 280 } }}>
                    <PhoneDisplay phone={h.telephone} note={h.telephone_note} label={`Call ${h.name}`} strong />
                  </Box>
                </Stack>
              ))}
            </Stack>
          </AccordionDetails>
        </Accordion>
      )}
    </Stack>
  )
}
