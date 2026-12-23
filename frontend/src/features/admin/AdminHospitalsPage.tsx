import {
  Box,
  FormControl,
  InputLabel,
  Link,
  MenuItem,
  Pagination,
  Paper,
  Select,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from '@mui/material'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link as RouterLink } from 'react-router'
import { CategoryChip, ErrorAlert, LoadingBlock, NotListed, PageHeader } from '../../components/common'
import { adminApi } from '../../services/endpoints'
import type { HospitalCategory } from '../../types/api'

export function AdminHospitalsPage() {
  const [q, setQ] = useState('')
  const [category, setCategory] = useState<HospitalCategory | ''>('')
  const [page, setPage] = useState(1)
  const list = useQuery({
    queryKey: ['admin', 'hospitals', q, category, page],
    queryFn: () => adminApi.hospitals({ q, category, page, page_size: 25 }),
    placeholderData: keepPreviousData,
  })
  const pages = list.data ? Math.max(1, Math.ceil(list.data.total / 25)) : 1

  return (
    <>
      <PageHeader title="Hospital directory" subtitle="Imported from the source workbook. Edits made here are stored in the application database; the workbook itself is never modified." />
      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} sx={{ mb: 2 }}>
        <TextField label="Search name or address" value={q} onChange={(e) => { setQ(e.target.value); setPage(1) }} sx={{ maxWidth: 360 }} />
        <FormControl sx={{ minWidth: 200 }}>
          <InputLabel id="c">Category</InputLabel>
          <Select labelId="c" label="Category" value={category} onChange={(e) => { setCategory(e.target.value as HospitalCategory | ''); setPage(1) }}>
            <MenuItem value="">All</MenuItem>
            <MenuItem value="Government">Government</MenuItem>
            <MenuItem value="Private">Private</MenuItem>
            <MenuItem value="Unknown">Unknown</MenuItem>
          </Select>
        </FormControl>
      </Stack>
      {list.isError ? (
        <ErrorAlert error={list.error} />
      ) : !list.data ? (
        <LoadingBlock rows={5} height={40} />
      ) : (
        <>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>{list.data.total} hospitals</Typography>
          <Paper variant="outlined" sx={{ overflowX: 'auto' }}>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Name</TableCell>
                  <TableCell>Category</TableCell>
                  <TableCell>Locality</TableCell>
                  <TableCell>Telephone</TableCell>
                  <TableCell>Departments</TableCell>
                  <TableCell>Source URL</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {list.data.items.map((h) => (
                  <TableRow key={h.id} hover>
                    <TableCell><Link component={RouterLink} to={`/admin/hospitals/${h.id}`} sx={{ fontWeight: 600 }}>{h.name}</Link></TableCell>
                    <TableCell><CategoryChip category={h.category} /></TableCell>
                    <TableCell>{h.locality ?? <NotListed>—</NotListed>}</TableCell>
                    <TableCell sx={{ whiteSpace: 'nowrap' }}>{h.telephone ?? <NotListed>—</NotListed>}</TableCell>
                    <TableCell>{h.specialties.length}{h.is_multispeciality ? ' + multispeciality' : ''}</TableCell>
                    <TableCell>{h.verification_source_url ? 'Yes' : 'No'}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Paper>
          {pages > 1 && (
            <Box sx={{ display: 'flex', justifyContent: 'center', mt: 2 }}>
              <Pagination count={pages} page={page} onChange={(_, p) => setPage(p)} />
            </Box>
          )}
        </>
      )}
    </>
  )
}
