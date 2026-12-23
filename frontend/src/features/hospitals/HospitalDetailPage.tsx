import EventAvailableOutlinedIcon from '@mui/icons-material/EventAvailableOutlined'
import LocalPhoneOutlinedIcon from '@mui/icons-material/LocalPhoneOutlined'
import PlaceOutlinedIcon from '@mui/icons-material/PlaceOutlined'
import {
  Alert,
  AlertTitle,
  Box,
  Button,
  Chip,
  Divider,
  Paper,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableRow,
  Tooltip,
  Typography,
} from '@mui/material'
import { useQuery } from '@tanstack/react-query'
import { Link as RouterLink, useParams } from 'react-router'
import { CategoryChip, EmptyState, ErrorAlert, LoadingBlock, NotListed, PageHeader, PhoneDisplay, Section, SourceLink } from '../../components/common'
import { directoryApi } from '../../services/endpoints'
import { formatDateTime } from '../../utils/format'

export function HospitalDetailPage() {
  const id = Number(useParams().hospitalId)
  const query = useQuery({ queryKey: ['hospital', id], queryFn: () => directoryApi.hospital(id), enabled: Number.isFinite(id) })

  if (query.isLoading) return <LoadingBlock rows={4} height={120} />
  if (query.isError || !query.data) return <ErrorAlert error={query.error} onRetry={() => query.refetch()} />
  const h = query.data
  const bookable = h.departments.filter((d) => d.is_bookable)
  const services = h.departments.filter((d) => !d.is_bookable)

  return (
    <>
      <PageHeader
        back={{ to: '/hospitals', label: 'Hospital directory' }}
        title={h.name}
        subtitle={
          <Stack direction="row" spacing={1} sx={{ flexWrap: 'wrap', rowGap: 1, mt: 1 }}>
            <CategoryChip category={h.category} />
            {h.is_multispeciality && <Chip size="small" variant="outlined" label="Multispeciality" />}
            {h.locality && <Chip size="small" label={h.locality} />}
          </Stack>
        }
      />
      <Box sx={{ display: 'grid', gap: 3, gridTemplateColumns: { xs: '1fr', md: '360px 1fr' }, alignItems: 'start' }}>
        <Stack spacing={2}>
          <Paper variant="outlined" sx={{ p: 2.5 }}>
            <Typography variant="h5" component="h2" sx={{ mb: 1.5 }}>
              Contact & location
            </Typography>
            <Stack spacing={1.5}>
              <Stack direction="row" spacing={1}>
                <PlaceOutlinedIcon fontSize="small" sx={{ color: 'text.secondary', mt: '2px' }} aria-hidden />
                <Box>
                  <Typography variant="body2">{h.address ?? <NotListed>Address not listed in the directory</NotListed>}</Typography>
                  <Typography variant="body2" color="text.secondary">
                    {[h.district && `${h.district} district`, h.state, h.pincode && `PIN ${h.pincode}`].filter(Boolean).join(' · ')}
                  </Typography>
                </Box>
              </Stack>
              <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
                <LocalPhoneOutlinedIcon fontSize="small" sx={{ color: 'text.secondary' }} aria-hidden />
                <PhoneDisplay phone={h.telephone} note={h.telephone_note} label={`Call ${h.name}`} strong />
              </Stack>
              {h.verification_source_url ? (
                <SourceLink url={h.verification_source_url} />
              ) : (
                <Typography variant="caption" color="text.secondary">
                  No source web page is recorded for this entry in the directory.
                </Typography>
              )}
            </Stack>
            <Typography variant="caption" color="text.secondary" component="p" sx={{ mt: 2 }}>
              No map or distance is shown because the directory has no coordinates. Please confirm details with the hospital by phone.
            </Typography>
          </Paper>

          {h.data_notes.length > 0 && (
            <Alert severity="info" variant="outlined">
              <AlertTitle>Notes about this directory entry</AlertTitle>
              <Box component="ul" sx={{ m: 0, pl: 2 }}>
                {h.data_notes.map((n) => (
                  <li key={n.code + n.message}>
                    <Typography variant="body2">{n.message}</Typography>
                  </li>
                ))}
              </Box>
            </Alert>
          )}

          {h.specialty_raw && h.specialty_raw.trim() && (
            <Paper variant="outlined" sx={{ p: 2.5 }}>
              <Typography variant="h6" component="h2">
                Services as described in the directory
              </Typography>
              <Typography variant="body2" color="text.secondary" sx={{ mt: 0.75, whiteSpace: 'pre-wrap' }}>
                “{h.specialty_raw.trim()}”
              </Typography>
            </Paper>
          )}
        </Stack>

        <Box>
          <Section title="Departments and online appointments" id="departments">
            {bookable.length === 0 ? (
              <EmptyState
                title="No specific departments listed"
                description="The directory does not list specific departments for this hospital. Please contact the hospital directly."
              />
            ) : (
              <Paper variant="outlined">
                <Table aria-labelledby="departments">
                  <TableBody>
                    {bookable.map((d) => (
                      <TableRow key={d.id}>
                        <TableCell sx={{ width: '55%' }}>
                          <Typography sx={{ fontWeight: 600 }}>{d.name}</Typography>
                          {d.source_terms && d.source_terms.toLowerCase() !== d.name.toLowerCase() && (
                            <Typography variant="caption" color="text.secondary">
                              Listed as: {d.source_terms}
                            </Typography>
                          )}
                          {d.link_source === 'ADMIN' && (
                            <Typography variant="caption" color="text.secondary" component="div">
                              Added by an administrator
                            </Typography>
                          )}
                        </TableCell>
                        <TableCell>
                          {d.available_slot_count > 0 ? (
                            <Stack spacing={0.25}>
                              <Stack direction="row" spacing={0.75} sx={{ alignItems: 'center', color: 'success.main' }}>
                                <EventAvailableOutlinedIcon fontSize="small" aria-hidden />
                                <Typography variant="body2" sx={{ fontWeight: 600 }}>
                                  {d.available_slot_count} slot{d.available_slot_count === 1 ? '' : 's'}
                                </Typography>
                              </Stack>
                              {d.next_available_at && (
                                <Typography variant="caption" color="text.secondary">
                                  Next: {formatDateTime(d.next_available_at)}
                                </Typography>
                              )}
                            </Stack>
                          ) : (
                            <Typography variant="body2" color="text.secondary">
                              No online slots published
                            </Typography>
                          )}
                        </TableCell>
                        <TableCell align="right">
                          {d.available_slot_count > 0 && (
                            <Button component={RouterLink} to={`/hospitals/${h.id}/book?specialty=${d.id}`} variant="contained" size="small">
                              View slots
                            </Button>
                          )}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </Paper>
            )}
            {bookable.length > 0 && bookable.every((d) => d.available_slot_count === 0) && (
              <Alert severity="info" sx={{ mt: 2 }}>
                No online appointment slots are currently published for this hospital. Please call the hospital to arrange a visit.
              </Alert>
            )}
          </Section>

          {services.length > 0 && (
            <Section title="Other listed services" id="services">
              <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1 }}>
                {services.map((s) => (
                  <Tooltip key={s.id} title="Listed in the directory; not bookable online">
                    <Chip label={s.name} variant="outlined" />
                  </Tooltip>
                ))}
              </Box>
              {services.some((s) => s.slug === 'emergency-trauma') && (
                <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
                  In an emergency, call 112 or 108. Emergency care is never booked through this app.
                </Typography>
              )}
            </Section>
          )}

          {h.doctors.length > 0 && (
            <Section title="Doctors added by the hospital" id="doctors">
              <Paper variant="outlined">
                {h.doctors.map((d, i) => (
                  <Box key={d.id}>
                    {i > 0 && <Divider />}
                    <Box sx={{ p: 2 }}>
                      <Typography sx={{ fontWeight: 600 }}>{d.full_name}</Typography>
                      <Typography variant="body2" color="text.secondary">
                        {[d.qualification, d.specialties?.map((s) => s.name).join(', ')].filter(Boolean).join(' · ')}
                      </Typography>
                    </Box>
                  </Box>
                ))}
              </Paper>
            </Section>
          )}
          <Typography variant="caption" color="text.secondary" component="p">
            Source: {h.source_file ?? 'directory'}{h.source_row ? `, row ${h.source_row}` : ''}. Doctor profiles appear only when hospital
            staff add them; none are generated from the directory.
          </Typography>
        </Box>
      </Box>
    </>
  )
}
