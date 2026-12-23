import InfoOutlinedIcon from '@mui/icons-material/InfoOutlined'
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
  Tab,
  Tabs,
  Typography,
} from '@mui/material'
import { useMemo, useState } from 'react'
import { Link as RouterLink, Navigate, useLocation } from 'react-router'
import { ConfidenceChip, EmptyState } from '../../components/common'
import { HospitalCard } from '../../components/HospitalCard'
import type { GuidanceRecommendation, GuidanceResult, HospitalCategory, MatchTier } from '../../types/api'
import { EmergencyPanel } from './EmergencyPanel'
import { loadGuidance } from './guidanceStore'

const TIER_HEADINGS: Record<MatchTier, string> = {
  EXACT: 'Hospitals that list this department',
  RELATED: 'Hospitals that list a closely related department',
  MULTISPECIALITY_FALLBACK: 'Multispeciality hospitals (department not listed; please call to confirm)',
}

function RecommendationHospitals({ rec }: { rec: GuidanceRecommendation }) {
  const [category, setCategory] = useState<HospitalCategory | ''>('')
  const [slotsOnly, setSlotsOnly] = useState(false)
  const filtered = rec.hospitals.filter(
    (h) => (!category || h.category === category) && (!slotsOnly || h.available_slot_count > 0),
  )
  const tiers = (['EXACT', 'RELATED', 'MULTISPECIALITY_FALLBACK'] as MatchTier[])
    .map((tier) => ({ tier, items: filtered.filter((h) => h.match_tier === tier) }))
    .filter((g) => g.items.length > 0)

  return (
    <Box>
      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} sx={{ mb: 2, alignItems: { sm: 'center' } }}>
        <FormControl size="small" sx={{ minWidth: 200 }}>
          <InputLabel id="cat-label">Hospital type</InputLabel>
          <Select labelId="cat-label" label="Hospital type" value={category} onChange={(e) => setCategory(e.target.value as HospitalCategory | '')}>
            <MenuItem value="">All types</MenuItem>
            <MenuItem value="Government">Government</MenuItem>
            <MenuItem value="Private">Private</MenuItem>
          </Select>
        </FormControl>
        <FormControlLabel control={<Switch checked={slotsOnly} onChange={(e) => setSlotsOnly(e.target.checked)} />} label="Only hospitals with online slots" />
        <Typography variant="body2" color="text.secondary" sx={{ ml: { sm: 'auto' } }}>
          Sorted by how directly the hospital lists the department, then by name. Not a quality ranking.
        </Typography>
      </Stack>
      {tiers.length === 0 ? (
        <EmptyState
          title="No hospitals match these filters"
          description={slotsOnly ? 'No hospital has published online slots for this department yet. Try turning off the filter and calling the hospital.' : 'Try a different hospital type.'}
        />
      ) : (
        <Stack spacing={3}>
          {tiers.map(({ tier, items }) => (
            <Box key={tier}>
              <Typography variant="h5" component="h3" sx={{ mb: 1.5 }}>
                {TIER_HEADINGS[tier]} <Box component="span" sx={{ color: 'text.secondary', fontWeight: 500 }}>({items.length})</Box>
              </Typography>
              <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' } }}>
                {items.map((h) => (
                  <HospitalCard key={h.id} hospital={h} highlightSlug={rec.slug} bookSpecialtyId={rec.specialty_id} />
                ))}
              </Box>
            </Box>
          ))}
        </Stack>
      )}
    </Box>
  )
}

export function GuidanceResultsPage() {
  const location = useLocation()
  const result = useMemo<GuidanceResult | null>(
    () => (location.state as { result?: GuidanceResult } | null)?.result ?? loadGuidance(),
    [location.state],
  )
  const [tab, setTab] = useState(0)

  if (!result) return <Navigate to="/guidance" replace />
  if (result.is_emergency) {
    return (
      <Box sx={{ maxWidth: 900 }}>
        <EmergencyPanel result={result} />
        <Typography variant="body2" color="text.secondary" sx={{ mt: 3 }}>
          {result.disclaimer}
        </Typography>
        <Button component={RouterLink} to="/guidance" sx={{ mt: 1 }}>
          Start a new description
        </Button>
      </Box>
    )
  }

  const rec = result.recommendations[Math.min(tab, result.recommendations.length - 1)]
  return (
    <Stack spacing={3}>
      <Box>
        <Typography variant="overline" color="primary">
          Guidance result
        </Typography>
        <Typography variant="h2" component="h1">
          Suggested department{result.recommendations.length > 1 ? 's' : ''} to consult
        </Typography>
      </Box>

      <Paper variant="outlined" sx={{ p: { xs: 2, sm: 3 } }}>
        <Stack direction="row" spacing={1} sx={{ alignItems: 'center', mb: 1, flexWrap: 'wrap', rowGap: 1 }}>
          {result.confidence && <ConfidenceChip confidence={result.confidence} />}
          {result.child_context && <Chip size="small" label="About a child" />}
          {result.body_systems.map((b) => (
            <Chip key={b} size="small" variant="outlined" label={b} />
          ))}
        </Stack>
        <Typography sx={{ fontSize: '1.05rem' }}>{result.message}</Typography>
        {result.concepts.length > 0 && (
          <Box sx={{ mt: 2 }}>
            <Typography variant="subtitle2" sx={{ mb: 0.75 }}>
              What we recognised in your description
            </Typography>
            <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.75 }}>
              {result.concepts.map((c) => (
                <Chip key={c.code + c.matched_phrase} size="small" label={`${c.label} (“${c.matched_phrase}”)`} variant="outlined" />
              ))}
            </Box>
          </Box>
        )}
        {result.cautions.map((c) => (
          <Alert key={c.code} severity="warning" sx={{ mt: 2 }}>
            {c.message}
          </Alert>
        ))}
        <Stack direction="row" spacing={1} sx={{ mt: 2, color: 'text.secondary', alignItems: 'flex-start' }}>
          <InfoOutlinedIcon fontSize="small" aria-hidden sx={{ mt: '2px' }} />
          <Typography variant="body2">{result.disclaimer}</Typography>
        </Stack>
      </Paper>

      {result.recommendations.length === 0 ? (
        <EmptyState title="No department suggestion available" description="Please contact a hospital for a general clinical assessment." />
      ) : (
        <Box>
          <Tabs
            value={Math.min(tab, result.recommendations.length - 1)}
            onChange={(_, v: number) => setTab(v)}
            variant="scrollable"
            allowScrollButtonsMobile
            aria-label="Suggested departments"
            sx={{ borderBottom: 1, borderColor: 'divider', mb: 2 }}
          >
            {result.recommendations.map((r) => (
              <Tab key={r.slug} label={`${r.name} · ${r.hospital_count}`} sx={{ textTransform: 'none', fontWeight: 600 }} />
            ))}
          </Tabs>
          <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1} sx={{ mb: 2, alignItems: { sm: 'center' } }}>
            <Typography variant="h3" component="h2">
              {rec.name}
            </Typography>
            <ConfidenceChip confidence={rec.confidence} />
            {rec.source === 'fallback' && <Chip size="small" label="General assessment suggested" />}
          </Stack>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
            {rec.reason}
          </Typography>
          <RecommendationHospitals key={rec.slug} rec={rec} />
        </Box>
      )}
      <Box>
        <Button component={RouterLink} to="/guidance">
          Describe different symptoms
        </Button>
      </Box>
    </Stack>
  )
}
