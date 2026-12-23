import { Box, Button, Paper, Stack, Table, TableBody, TableCell, TableRow, Typography } from '@mui/material'
import { useQuery } from '@tanstack/react-query'
import { Link as RouterLink } from 'react-router'
import { ErrorAlert, LoadingBlock, PageHeader, Section, StatTile } from '../../components/common'
import { adminApi } from '../../services/endpoints'
import { formatDateTime } from '../../utils/format'

const SUMMARY_KEYS: [string, string][] = [
  ['total_source_rows', 'Source rows'],
  ['blank_rows_skipped', 'Blank rows skipped'],
  ['hospitals_in_file', 'Hospitals in file'],
  ['categories_normalized', 'Categories normalised'],
  ['unknown_categories', 'Unknown categories'],
  ['missing_specialty', 'Missing specialty text'],
  ['missing_address', 'Missing address'],
  ['valid_source_urls', 'Valid source URLs'],
  ['canonical_specialties_linked', 'Specialties linked'],
  ['warning_count', 'Warnings'],
]

export function AdminOverviewPage() {
  const q = useQuery({ queryKey: ['admin', 'overview'], queryFn: adminApi.overview })
  if (q.isLoading) return <LoadingBlock rows={3} height={90} />
  if (q.isError || !q.data) return <ErrorAlert error={q.error} onRetry={() => q.refetch()} />
  const d = q.data
  const summary = d.latest_import?.summary ?? {}

  return (
    <>
      <PageHeader overline="Administration" title="Overview" subtitle="Counts are computed live from the database. Nothing here is estimated." />
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr 1fr', md: 'repeat(4, 1fr)' }, mb: 4 }}>
        <StatTile label="Hospitals (active)" value={d.hospitals_total} hint={`${d.hospitals_inactive} inactive`} />
        <StatTile label="Government / Private / Unknown" value={`${d.hospitals_by_category.Government} / ${d.hospitals_by_category.Private} / ${d.hospitals_by_category.Unknown}`} />
        <StatTile label="With a source URL" value={d.hospitals_with_source_url} hint="Only these show a source link" />
        <StatTile label="Canonical specialties" value={d.specialties_total} hint={`${d.specialties_linked} linked to hospitals`} />
        <StatTile label="Staff accounts" value={d.users_by_role.HOSPITAL_STAFF} hint={`${d.users_by_role.ADMIN} admin, ${d.users_by_role.PATIENT} patients`} />
        <StatTile label="Doctor profiles (active)" value={d.doctors_active} hint="Entered by staff; none imported" />
        <StatTile label="Open future slots" value={d.open_future_slots} />
        <StatTile label="Appointments today" value={d.appointments_today} />
      </Box>
      <Section title="Latest directory import" action={<Button component={RouterLink} to="/admin/import">Import audit</Button>}>
        {d.latest_import ? (
          <Paper variant="outlined" sx={{ p: 2.5 }}>
            <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} sx={{ mb: 2, justifyContent: 'space-between' }}>
              <Typography variant="body2">
                <strong>{d.latest_import.status}</strong> · {d.latest_import.source_file} · sheet “{d.latest_import.sheet_name}” ·{' '}
                {formatDateTime(d.latest_import.started_at)} · by {d.latest_import.triggered_by}
              </Typography>
              <Typography variant="caption" color="text.secondary" sx={{ fontFamily: 'monospace' }}>
                SHA-256 {d.latest_import.source_sha256?.slice(0, 16)}…
              </Typography>
            </Stack>
            <Table size="small">
              <TableBody>
                {SUMMARY_KEYS.map(([key, label]) => (
                  <TableRow key={key}>
                    <TableCell>{label}</TableCell>
                    <TableCell align="right" sx={{ fontVariantNumeric: 'tabular-nums' }}>{String(summary[key] ?? '—')}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Paper>
        ) : (
          <Typography color="text.secondary">No import has been run yet.</Typography>
        )}
      </Section>
    </>
  )
}
