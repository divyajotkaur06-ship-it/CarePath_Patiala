import {
  Alert,
  Box,
  Button,
  Chip,
  FormControl,
  InputLabel,
  MenuItem,
  Paper,
  Select,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  Typography,
} from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { ErrorAlert, LoadingBlock, PageHeader, Section } from '../../components/common'
import { adminApi } from '../../services/endpoints'
import { errorMessage } from '../../utils/errors'
import { formatDateTime } from '../../utils/format'

export function AdminImportPage() {
  const queryClient = useQueryClient()
  const runs = useQuery({ queryKey: ['admin', 'import', 'runs'], queryFn: adminApi.importRuns })
  const [selected, setSelected] = useState<number | null>(null)
  const runId = selected ?? runs.data?.[0]?.id ?? null
  const detail = useQuery({ queryKey: ['admin', 'import', 'run', runId], queryFn: () => adminApi.importRun(runId!), enabled: !!runId })
  const [severity, setSeverity] = useState<'ALL' | 'WARNING' | 'INFO'>('ALL')
  const rerun = useMutation({
    mutationFn: adminApi.runImport,
    onSuccess: (run) => {
      setSelected(run.id)
      queryClient.invalidateQueries({ queryKey: ['admin'] })
      queryClient.invalidateQueries({ queryKey: ['hospitals'] })
    },
  })
  const summary = (detail.data?.summary ?? {}) as Record<string, unknown>
  const warnings = (detail.data?.warnings ?? []).filter((w) => severity === 'ALL' || w.severity === severity)

  return (
    <>
      <PageHeader
        title="Import audit"
        subtitle="The importer reads the workbook read-only, preserves raw values, applies safe normalisation and records every anomaly. Re-running never duplicates hospitals."
        actions={<Button variant="contained" disabled={rerun.isPending} onClick={() => rerun.mutate()}>{rerun.isPending ? 'Importing…' : 'Re-run import'}</Button>}
      />
      {rerun.isError && <Alert severity="error" sx={{ mb: 2 }}>{errorMessage(rerun.error)}</Alert>}
      {rerun.isSuccess && <Alert severity="success" sx={{ mb: 2 }}>Import completed: {String(rerun.data.summary?.hospitals_created ?? 0)} created, {String(rerun.data.summary?.hospitals_updated ?? 0)} updated, {String(rerun.data.summary?.hospitals_unchanged ?? 0)} unchanged.</Alert>}
      {runs.isError && <ErrorAlert error={runs.error} />}
      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} sx={{ mb: 3 }}>
        <FormControl sx={{ minWidth: 320 }}>
          <InputLabel id="run">Import run</InputLabel>
          <Select labelId="run" label="Import run" value={runId ?? ''} onChange={(e) => setSelected(Number(e.target.value))}>
            {runs.data?.map((r) => (
              <MenuItem key={r.id} value={r.id}>#{r.id} · {r.status} · {formatDateTime(r.started_at)} · {r.triggered_by}</MenuItem>
            ))}
          </Select>
        </FormControl>
      </Stack>
      {detail.isLoading ? <LoadingBlock rows={3} height={60} /> : detail.data && (
        <>
          <Section title="Summary">
            <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' } }}>
              <Paper variant="outlined" sx={{ overflowX: 'auto' }}>
                <Table size="small">
                  <TableBody>
                    {['source_file', 'sheet_name', 'total_source_rows', 'blank_rows_skipped', 'hospitals_in_file', 'hospitals_created', 'hospitals_updated',
                      'hospitals_unchanged', 'hospitals_skipped_manual_edit', 'categories_normalized', 'unknown_categories', 'missing_specialty',
                      'no_specific_specialty_linked', 'missing_address', 'valid_source_urls', 'source_values_not_url', 'without_source_url',
                      'canonical_specialties_linked', 'hospital_specialty_links'].map((k) => (
                      <TableRow key={k}>
                        <TableCell>{k.replace(/_/g, ' ')}</TableCell>
                        <TableCell align="right" sx={{ fontVariantNumeric: 'tabular-nums' }}>{String(summary[k] ?? '—')}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </Paper>
              <Stack spacing={2}>
                <Paper variant="outlined" sx={{ p: 2 }}>
                  <Typography variant="h6" component="h3">Categories</Typography>
                  <Typography variant="body2">{Object.entries((summary.category_counts ?? {}) as Record<string, number>).map(([k, v]) => `${k}: ${v}`).join(' · ')}</Typography>
                  <Typography variant="caption" color="text.secondary">Raw values: {((summary.raw_category_values ?? []) as string[]).map((v) => `“${v}”`).join(', ')}</Typography>
                </Paper>
                <Paper variant="outlined" sx={{ p: 2 }}>
                  <Typography variant="h6" component="h3">Localities (from address text)</Typography>
                  <Typography variant="body2">{Object.entries((summary.locality_counts ?? {}) as Record<string, number>).map(([k, v]) => `${k}: ${v}`).join(' · ')}</Typography>
                </Paper>
                <Paper variant="outlined" sx={{ p: 2 }}>
                  <Typography variant="h6" component="h3">Warnings by code</Typography>
                  <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.75, mt: 1 }}>
                    {Object.entries((summary.warnings_by_code ?? {}) as Record<string, number>).map(([k, v]) => <Chip key={k} size="small" label={`${k}: ${v}`} />)}
                  </Box>
                </Paper>
              </Stack>
            </Box>
          </Section>
          <Section
            title={`Warnings and notes (${warnings.length})`}
            action={
              <Select size="small" value={severity} onChange={(e) => setSeverity(e.target.value as typeof severity)}>
                <MenuItem value="ALL">All</MenuItem>
                <MenuItem value="WARNING">Warnings</MenuItem>
                <MenuItem value="INFO">Info</MenuItem>
              </Select>
            }
          >
            <Paper variant="outlined" sx={{ overflowX: 'auto' }}>
              <Table size="small">
                <TableHead>
                  <TableRow>
                    <TableCell>Row</TableCell>
                    <TableCell>Code</TableCell>
                    <TableCell>Field</TableCell>
                    <TableCell>Message</TableCell>
                    <TableCell>Raw value</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {warnings.map((w, i) => (
                    <TableRow key={i}>
                      <TableCell>{w.source_row ?? '—'}</TableCell>
                      <TableCell><Chip size="small" color={w.severity === 'WARNING' ? 'warning' : 'default'} variant="outlined" label={w.code} /></TableCell>
                      <TableCell>{w.field ?? '—'}</TableCell>
                      <TableCell>{w.message}</TableCell>
                      <TableCell sx={{ fontFamily: 'monospace', fontSize: 12, whiteSpace: 'pre-wrap', maxWidth: 280 }}>{w.raw_value ?? ''}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </Paper>
          </Section>
        </>
      )}
    </>
  )
}
