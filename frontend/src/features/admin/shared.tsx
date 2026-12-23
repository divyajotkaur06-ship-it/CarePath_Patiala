import { Autocomplete, TextField } from '@mui/material'
import { useQuery } from '@tanstack/react-query'
import { adminApi } from '../../services/endpoints'
import type { HospitalSummary } from '../../types/api'

/** Loads the full directory once (it is small: < 100 records) for admin pickers. */
export function useAllHospitals() {
  return useQuery({
    queryKey: ['admin', 'hospitals', 'all'],
    queryFn: async () => (await adminApi.hospitals({ page: 1, page_size: 100 })).items,
    staleTime: 60_000,
  })
}

export function HospitalAutocomplete({
  value,
  onChange,
  label = 'Hospital',
}: {
  value: number | null
  onChange: (id: number | null) => void
  label?: string
}) {
  const all = useAllHospitals()
  const options = all.data ?? []
  return (
    <Autocomplete<HospitalSummary>
      options={options}
      loading={all.isLoading}
      value={options.find((h) => h.id === value) ?? null}
      onChange={(_, h) => onChange(h?.id ?? null)}
      getOptionLabel={(h) => h.name}
      isOptionEqualToValue={(a, b) => a.id === b.id}
      renderInput={(params) => <TextField {...params} label={label} />}
      sx={{ minWidth: 280 }}
    />
  )
}

export function HospitalMultiAutocomplete({ value, onChange }: { value: number[]; onChange: (ids: number[]) => void }) {
  const all = useAllHospitals()
  const options = all.data ?? []
  return (
    <Autocomplete<HospitalSummary, true>
      multiple
      options={options}
      loading={all.isLoading}
      value={options.filter((h) => value.includes(h.id))}
      onChange={(_, list) => onChange(list.map((h) => h.id))}
      getOptionLabel={(h) => h.name}
      isOptionEqualToValue={(a, b) => a.id === b.id}
      renderInput={(params) => <TextField {...params} label="Assigned hospitals" />}
    />
  )
}
