import SearchIcon from '@mui/icons-material/Search'
import {
  Box,
  Button,
  FormControl,
  FormControlLabel,
  InputAdornment,
  InputLabel,
  MenuItem,
  Pagination,
  Paper,
  Select,
  Stack,
  Switch,
  TextField,
  Typography,
} from '@mui/material'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useSearchParams } from 'react-router'
import { EmptyState, ErrorAlert, LoadingBlock, PageHeader } from '../../components/common'
import { HospitalCard } from '../../components/HospitalCard'
import { directoryApi } from '../../services/endpoints'
import type { HospitalCategory } from '../../types/api'

const PAGE_SIZE = 12

export function HospitalSearchPage() {
  const [params, setParams] = useSearchParams()
  const q = params.get('q') ?? ''
  const specialty = params.get('specialty') ?? ''
  const category = (params.get('category') ?? '') as HospitalCategory | ''
  const locality = params.get('locality') ?? ''
  const pincode = params.get('pincode') ?? ''
  const hasSlots = params.get('has_slots') === 'true'
  const page = Math.max(1, Number(params.get('page') ?? '1') || 1)
  const [qInput, setQInput] = useState(q)
  const [syncedQ, setSyncedQ] = useState(q)
  if (syncedQ !== q) {
    setSyncedQ(q)
    setQInput(q)
  }

  const specialties = useQuery({ queryKey: ['specialties', 'all'], queryFn: () => directoryApi.specialties() })
  const facets = useQuery({ queryKey: ['facets'], queryFn: directoryApi.facets })
  const results = useQuery({
    queryKey: ['hospitals', { q, specialty, category, locality, pincode, hasSlots, page }],
    queryFn: () =>
      directoryApi.search({ q, specialty, category, locality, pincode, has_slots: hasSlots || undefined, page, page_size: PAGE_SIZE }),
    placeholderData: keepPreviousData,
  })

  const update = (changes: Record<string, string | null>) => {
    const next = new URLSearchParams(params)
    for (const [k, v] of Object.entries(changes)) {
      if (v) next.set(k, v)
      else next.delete(k)
    }
    if (!('page' in changes)) next.delete('page')
    setParams(next, { replace: true })
  }

  const clearAll = () => {
    setQInput('')
    setParams(new URLSearchParams(), { replace: true })
  }
  const anyFilter = q || specialty || category || locality || pincode || hasSlots
  const pages = results.data ? Math.max(1, Math.ceil(results.data.total / PAGE_SIZE)) : 1

  return (
    <>
      <PageHeader
        overline="Hospital directory"
        title="Find hospitals in the Patiala area"
        subtitle="Search the imported directory by name, address, department, type, locality or PIN code. Results are listed alphabetically: there is no rating or distance ranking."
      />
      <Paper variant="outlined" sx={{ p: 2, mb: 3 }}>
        <Box
          component="form"
          role="search"
          onSubmit={(e) => {
            e.preventDefault()
            update({ q: qInput.trim() || null })
          }}
          sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: '2fr 1.4fr 1fr' } }}
        >
          <TextField
            label="Hospital name or address"
            value={qInput}
            onChange={(e) => setQInput(e.target.value)}
            slotProps={{
              input: {
                endAdornment: (
                  <InputAdornment position="end">
                    <Button type="submit" size="small" startIcon={<SearchIcon />}>
                      Search
                    </Button>
                  </InputAdornment>
                ),
              },
            }}
          />
          <FormControl>
            <InputLabel id="spec-label">Department</InputLabel>
            <Select labelId="spec-label" label="Department" value={specialty} onChange={(e) => update({ specialty: e.target.value || null })}>
              <MenuItem value="">Any department</MenuItem>
              {specialties.data?.map((s) => (
                <MenuItem key={s.slug} value={s.slug}>
                  {s.name} ({s.hospital_count})
                </MenuItem>
              ))}
            </Select>
          </FormControl>
          <FormControl>
            <InputLabel id="type-label">Type</InputLabel>
            <Select labelId="type-label" label="Type" value={category} onChange={(e) => update({ category: e.target.value || null })}>
              <MenuItem value="">Any type</MenuItem>
              <MenuItem value="Government">Government ({facets.data?.categories.Government ?? '…'})</MenuItem>
              <MenuItem value="Private">Private ({facets.data?.categories.Private ?? '…'})</MenuItem>
              <MenuItem value="Unknown">Category not stated ({facets.data?.categories.Unknown ?? '…'})</MenuItem>
            </Select>
          </FormControl>
        </Box>
        <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} sx={{ mt: 2, alignItems: { sm: 'center' } }}>
          <FormControl size="small" sx={{ minWidth: 190 }}>
            <InputLabel id="loc-label">Locality (from address)</InputLabel>
            <Select labelId="loc-label" label="Locality (from address)" value={locality} onChange={(e) => update({ locality: e.target.value || null })}>
              <MenuItem value="">Any locality</MenuItem>
              {facets.data?.localities.map((l) => (
                <MenuItem key={l.value} value={l.value}>
                  {l.value} ({l.count})
                </MenuItem>
              ))}
            </Select>
          </FormControl>
          <FormControl size="small" sx={{ minWidth: 150 }}>
            <InputLabel id="pin-label">PIN code</InputLabel>
            <Select labelId="pin-label" label="PIN code" value={pincode} onChange={(e) => update({ pincode: e.target.value || null })}>
              <MenuItem value="">Any PIN</MenuItem>
              {facets.data?.pincodes.map((p) => (
                <MenuItem key={p.value} value={p.value}>
                  {p.value} ({p.count})
                </MenuItem>
              ))}
            </Select>
          </FormControl>
          <FormControlLabel
            control={<Switch checked={hasSlots} onChange={(e) => update({ has_slots: e.target.checked ? 'true' : null })} />}
            label="Has online slots"
          />
          {anyFilter && (
            <Button onClick={clearAll} sx={{ ml: { sm: 'auto' } }}>
              Clear filters
            </Button>
          )}
        </Stack>
      </Paper>

      {results.isError ? (
        <ErrorAlert error={results.error} onRetry={() => results.refetch()} />
      ) : results.isLoading || !results.data ? (
        <LoadingBlock rows={4} height={180} />
      ) : results.data.total === 0 ? (
        <EmptyState
          title="No hospitals match your search"
          description="Try a shorter name, a different department, or clear the filters."
          action={anyFilter ? <Button onClick={clearAll}>Clear filters</Button> : undefined}
        />
      ) : (
        <>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }} aria-live="polite">
            {results.data.total} hospital{results.data.total === 1 ? '' : 's'} found
          </Typography>
          <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' }, opacity: results.isFetching ? 0.7 : 1 }}>
            {results.data.items.map((h) => (
              <HospitalCard key={h.id} hospital={h} highlightSlug={specialty || undefined}
                bookSpecialtyId={specialty ? specialties.data?.find((s) => s.slug === specialty)?.id : undefined} />
            ))}
          </Box>
          {pages > 1 && (
            <Stack sx={{ mt: 3, alignItems: 'center' }}>
              <Pagination count={pages} page={page} onChange={(_, p) => update({ page: String(p) })} color="primary" />
            </Stack>
          )}
        </>
      )}
    </>
  )
}
