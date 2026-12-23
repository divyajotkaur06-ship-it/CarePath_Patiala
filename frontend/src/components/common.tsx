import ArrowBackIcon from '@mui/icons-material/ArrowBack'
import InboxOutlinedIcon from '@mui/icons-material/InboxOutlined'
import OpenInNewIcon from '@mui/icons-material/OpenInNew'
import ScienceOutlinedIcon from '@mui/icons-material/ScienceOutlined'
import {
  Alert,
  AlertTitle,
  Box,
  Button,
  Chip,
  Link,
  Paper,
  Skeleton,
  Stack,
  Tooltip,
  Typography,
  type ChipProps,
} from '@mui/material'
import type { ReactNode } from 'react'
import { Link as RouterLink } from 'react-router'
import type { AppointmentStatus, Confidence, HospitalCategory, SlotStatus, TokenStatus } from '../types/api'
import { errorMessage } from '../utils/errors'
import { isHttpUrl, sentenceCase, telHref } from '../utils/format'

// Screen-reader-only text. Pixel strings on purpose: in `sx`, width: 1 means 100%.
export const visuallyHidden = {
  position: 'absolute',
  width: '1px',
  height: '1px',
  padding: 0,
  margin: '-1px',
  overflow: 'hidden',
  clip: 'rect(0 0 0 0)',
  whiteSpace: 'nowrap',
  border: 0,
} as const

export function PageHeader({
  title,
  subtitle,
  actions,
  back,
  overline,
}: {
  title: ReactNode
  subtitle?: ReactNode
  actions?: ReactNode
  back?: { to: string; label: string }
  overline?: string
}) {
  return (
    <Box sx={{ mb: 3 }}>
      {back && (
        <Button component={RouterLink} to={back.to} startIcon={<ArrowBackIcon />} size="small" sx={{ mb: 1, ml: -1 }}>
          {back.label}
        </Button>
      )}
      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} sx={{ justifyContent: 'space-between', alignItems: { sm: 'flex-end' } }}>
        <Box sx={{ minWidth: 0 }}>
          {overline && (
            <Typography variant="overline" color="primary">
              {overline}
            </Typography>
          )}
          <Typography variant="h2" component="h1">
            {title}
          </Typography>
          {subtitle && (
            // div, not p: callers may pass block content such as chips.
            <Typography component="div" color="text.secondary" sx={{ mt: 0.75, maxWidth: 760 }}>
              {subtitle}
            </Typography>
          )}
        </Box>
        {actions && <Stack direction="row" spacing={1} sx={{ flexShrink: 0 }}>{actions}</Stack>}
      </Stack>
    </Box>
  )
}

export function LoadingBlock({ rows = 3, height = 72 }: { rows?: number; height?: number }) {
  return (
    <Stack spacing={1.5} aria-busy="true" aria-live="polite">
      {Array.from({ length: rows }).map((_, i) => (
        <Skeleton key={i} variant="rounded" height={height} />
      ))}
    </Stack>
  )
}

export function ErrorAlert({ error, onRetry, title }: { error: unknown; onRetry?: () => void; title?: string }) {
  return (
    <Alert
      severity="error"
      action={
        onRetry ? (
          <Button color="inherit" size="small" onClick={onRetry}>
            Retry
          </Button>
        ) : undefined
      }
    >
      {title && <AlertTitle>{title}</AlertTitle>}
      {errorMessage(error)}
    </Alert>
  )
}

export function EmptyState({ title, description, action, icon }: { title: string; description?: ReactNode; action?: ReactNode; icon?: ReactNode }) {
  return (
    <Paper variant="outlined" sx={{ p: { xs: 3, sm: 5 }, textAlign: 'center', borderStyle: 'dashed' }}>
      <Box sx={{ color: 'text.secondary', mb: 1, '& svg': { fontSize: 40 } }}>{icon ?? <InboxOutlinedIcon />}</Box>
      <Typography variant="h5" component="p">
        {title}
      </Typography>
      {description && (
        <Typography color="text.secondary" sx={{ mt: 0.75, maxWidth: 520, mx: 'auto' }}>
          {description}
        </Typography>
      )}
      {action && <Box sx={{ mt: 2 }}>{action}</Box>}
    </Paper>
  )
}

export function CategoryChip({ category }: { category: HospitalCategory }) {
  const props: Record<HospitalCategory, ChipProps> = {
    Government: { color: 'primary', variant: 'outlined' },
    Private: { color: 'secondary', variant: 'outlined' },
    Unknown: { color: 'default', variant: 'outlined' },
  }
  const label = category === 'Unknown' ? 'Category not stated' : category
  return <Chip size="small" label={label} {...props[category]} />
}

/** Shows a link only when the directory actually holds an http(s) source URL. Never a blanket "verified" badge. */
export function SourceLink({ url, compact = false }: { url: string | null | undefined; compact?: boolean }) {
  if (!isHttpUrl(url)) return null
  return (
    <Tooltip title="The directory lists a web page used as the source for this entry">
      <Link href={url} target="_blank" rel="noopener noreferrer" variant="body2" sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.5 }}>
        {compact ? 'Source available' : 'Source web page'}
        <OpenInNewIcon sx={{ fontSize: 14 }} aria-hidden />
        <Box component="span" sx={visuallyHidden}>
          (opens in a new tab)
        </Box>
      </Link>
    </Tooltip>
  )
}

export function DemoBadge({ size = 'small' }: { size?: 'small' | 'medium' }) {
  return (
    <Tooltip title="Development/demo availability created in this application. It is not published by the hospital.">
      <Chip
        size={size}
        icon={<ScienceOutlinedIcon />}
        label="Demo slot"
        sx={{ bgcolor: '#fff4e5', color: '#8a4b08', border: '1px solid #f7c98b', '& .MuiChip-icon': { color: '#b54708' } }}
      />
    </Tooltip>
  )
}

const APPT_COLORS: Record<AppointmentStatus, ChipProps['color']> = {
  BOOKED: 'primary',
  CHECKED_IN: 'info',
  IN_CONSULTATION: 'warning',
  COMPLETED: 'success',
  CANCELLED: 'default',
  NO_SHOW: 'error',
}
const APPT_LABELS: Record<AppointmentStatus, string> = {
  BOOKED: 'Booked',
  CHECKED_IN: 'Checked in',
  IN_CONSULTATION: 'With clinician',
  COMPLETED: 'Completed',
  CANCELLED: 'Cancelled',
  NO_SHOW: 'Missed',
}

export function AppointmentStatusChip({ status }: { status: AppointmentStatus }) {
  return <Chip size="small" color={APPT_COLORS[status]} variant={status === 'CANCELLED' ? 'outlined' : 'filled'} label={APPT_LABELS[status]} />
}

const SLOT_COLORS: Record<SlotStatus, ChipProps['color']> = { AVAILABLE: 'success', BOOKED: 'primary', BLOCKED: 'warning', CANCELLED: 'default' }
export function SlotStatusChip({ status }: { status: SlotStatus }) {
  return <Chip size="small" variant="outlined" color={SLOT_COLORS[status]} label={sentenceCase(status)} />
}

const TOKEN_COLORS: Record<TokenStatus, ChipProps['color']> = { WAITING: 'info', CALLED: 'warning', COMPLETED: 'success', SKIPPED: 'default' }
const TOKEN_LABELS: Record<TokenStatus, string> = { WAITING: 'Waiting', CALLED: 'Called in', COMPLETED: 'Completed', SKIPPED: 'Skipped' }
export function TokenStatusChip({ status }: { status: TokenStatus }) {
  return <Chip size="small" color={TOKEN_COLORS[status]} label={TOKEN_LABELS[status]} />
}

const CONF: Record<Confidence, { label: string; color: ChipProps['color']; hint: string }> = {
  HIGH: { label: 'Clear match', color: 'success', hint: 'Your description clearly matches this department.' },
  MODERATE: { label: 'Possible match', color: 'info', hint: 'Your description matches this department, but other options are also plausible.' },
  LOW: { label: 'Uncertain', color: 'default', hint: 'The description gives limited detail; treat this as a starting point.' },
}
export function ConfidenceChip({ confidence }: { confidence: Confidence }) {
  const c = CONF[confidence]
  return (
    <Tooltip title={c.hint}>
      <Chip size="small" variant="outlined" color={c.color} label={c.label} />
    </Tooltip>
  )
}

/**
 * Telephone as published in the directory. Numbers the importer flagged as possibly incomplete are shown as
 * plain text with a visible note instead of a tap-to-call link, so nobody is sent to a wrong number.
 */
export function PhoneDisplay({ phone, note, label, strong = false }: { phone: string | null; note?: string | null; label?: string; strong?: boolean }) {
  if (!phone) return <NotListed>Telephone not listed</NotListed>
  if (note) {
    return (
      <Box component="span" sx={{ display: 'inline-flex', flexDirection: 'column' }}>
        <Typography component="span" variant="body2" sx={{ fontWeight: strong ? 600 : 400 }}>
          {phone}
        </Typography>
        <Typography component="span" variant="caption" sx={{ color: 'warning.main' }}>
          {note}
        </Typography>
      </Box>
    )
  }
  return (
    <Link href={telHref(phone)} variant="body2" sx={{ fontWeight: strong ? 600 : 400 }} aria-label={label ? `${label}: ${phone}` : undefined}>
      {phone}
    </Link>
  )
}

export function NotListed({ children = 'Not listed' }: { children?: ReactNode }) {
  return (
    <Typography component="span" variant="body2" sx={{ color: 'text.secondary', fontStyle: 'italic' }}>
      {children}
    </Typography>
  )
}

export function StatTile({ label, value, hint }: { label: string; value: ReactNode; hint?: string }) {
  return (
    <Paper variant="outlined" sx={{ p: 2, height: '100%' }}>
      <Typography variant="body2" color="text.secondary" sx={{ fontWeight: 600 }}>
        {label}
      </Typography>
      <Typography sx={{ fontSize: '1.75rem', fontWeight: 700, mt: 0.5, fontVariantNumeric: 'tabular-nums' }}>{value}</Typography>
      {hint && (
        <Typography variant="caption" color="text.secondary">
          {hint}
        </Typography>
      )}
    </Paper>
  )
}

export function Section({ title, action, children, id }: { title: ReactNode; action?: ReactNode; children: ReactNode; id?: string }) {
  return (
    <Box component="section" aria-labelledby={id} sx={{ mb: 4 }}>
      <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center', mb: 1.5, gap: 2 }}>
        <Typography id={id} variant="h4" component="h2">
          {title}
        </Typography>
        {action}
      </Stack>
      {children}
    </Box>
  )
}
