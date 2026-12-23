import EventAvailableOutlinedIcon from '@mui/icons-material/EventAvailableOutlined'
import LocalPhoneOutlinedIcon from '@mui/icons-material/LocalPhoneOutlined'
import PlaceOutlinedIcon from '@mui/icons-material/PlaceOutlined'
import { Box, Button, Card, CardContent, Chip, Link, Stack, Typography } from '@mui/material'
import { Link as RouterLink } from 'react-router'
import type { HospitalSummary } from '../types/api'
import { CategoryChip, NotListed, PhoneDisplay, SourceLink } from './common'

interface Props {
  hospital: HospitalSummary
  highlightSlug?: string
  bookSpecialtyId?: number
  showTier?: boolean
}

/** Shows only directory-supported fields. No ratings, fees, distances or doctor counts: the data has none. */
export function HospitalCard({ hospital, highlightSlug, bookSpecialtyId, showTier }: Props) {
  const specialties = [...hospital.specialties].sort((a, b) =>
    a.slug === highlightSlug ? -1 : b.slug === highlightSlug ? 1 : a.name.localeCompare(b.name),
  )
  const shown = specialties.slice(0, 6)
  const more = specialties.length - shown.length
  const detailPath = `/hospitals/${hospital.id}`
  const bookPath = bookSpecialtyId ? `${detailPath}/book?specialty=${bookSpecialtyId}` : detailPath

  return (
    <Card component="article" aria-labelledby={`h-${hospital.id}`} sx={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      <CardContent sx={{ flexGrow: 1, pb: 1 }}>
        <Stack direction="row" spacing={1} sx={{ mb: 1, flexWrap: 'wrap', rowGap: 1, alignItems: 'center' }}>
          <CategoryChip category={hospital.category} />
          {hospital.is_multispeciality && <Chip size="small" variant="outlined" label="Multispeciality" />}
          {hospital.locality && hospital.locality !== 'Patiala' && <Chip size="small" label={hospital.locality} />}
        </Stack>
        <Typography id={`h-${hospital.id}`} variant="h5" component="h3" sx={{ mb: 0.5 }}>
          <Link component={RouterLink} to={detailPath} color="inherit" underline="hover">
            {hospital.name}
          </Link>
        </Typography>
        {showTier && hospital.match_tier_label && (
          <Typography variant="body2" color={hospital.match_tier === 'EXACT' ? 'success.main' : 'text.secondary'} sx={{ fontWeight: 600, mb: 1 }}>
            {hospital.match_tier_label}
          </Typography>
        )}

        <Stack spacing={0.75} sx={{ mt: 1 }}>
          <Stack direction="row" spacing={1} sx={{ alignItems: 'flex-start' }}>
            <PlaceOutlinedIcon fontSize="small" sx={{ color: 'text.secondary', mt: '2px' }} aria-hidden />
            <Typography variant="body2">
              {hospital.address ?? <NotListed>Address not listed</NotListed>}
              {hospital.pincode && (
                <Box component="span" sx={{ color: 'text.secondary' }}>
                  {' '}· PIN {hospital.pincode}
                </Box>
              )}
            </Typography>
          </Stack>
          <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
            <LocalPhoneOutlinedIcon fontSize="small" sx={{ color: 'text.secondary' }} aria-hidden />
            <PhoneDisplay phone={hospital.telephone} note={hospital.telephone_note} label={`Call ${hospital.name}`} />
          </Stack>
        </Stack>

        <Box sx={{ mt: 1.5, display: 'flex', flexWrap: 'wrap', gap: 0.75 }}>
          {shown.map((s) => (
            <Chip
              key={s.id}
              size="small"
              label={s.name}
              variant={s.slug === highlightSlug ? 'filled' : 'outlined'}
              color={s.slug === highlightSlug ? 'primary' : 'default'}
            />
          ))}
          {more > 0 && <Chip size="small" variant="outlined" label={`+${more} more`} />}
          {specialties.length === 0 && <NotListed>No specific departments listed in the directory</NotListed>}
        </Box>
      </CardContent>

      <Stack
        direction="row"
        sx={{ px: 2, pb: 2, pt: 1, gap: 1, flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between' }}
      >
        <Stack direction="row" sx={{ gap: 1, alignItems: 'center', flexWrap: 'wrap' }}>
          {hospital.available_slot_count > 0 ? (
            <Chip
              size="small"
              color="success"
              variant="outlined"
              icon={<EventAvailableOutlinedIcon />}
              label={`${hospital.available_slot_count} online slot${hospital.available_slot_count === 1 ? '' : 's'}`}
            />
          ) : (
            <Typography variant="caption" color="text.secondary">
              No online slots published
            </Typography>
          )}
          <SourceLink url={hospital.verification_source_url} compact />
        </Stack>
        <Stack direction="row" spacing={1}>
          <Button component={RouterLink} to={detailPath} size="small" variant="outlined">
            View details
          </Button>
          {hospital.available_slot_count > 0 && (
            <Button component={RouterLink} to={bookPath} size="small" variant="contained">
              View slots
            </Button>
          )}
        </Stack>
      </Stack>
    </Card>
  )
}
