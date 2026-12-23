import { alpha, createTheme } from '@mui/material/styles'

// Restrained clinical palette: deep teal primary, slate neutrals, clear semantic colours.
const teal = { main: '#0b5563', light: '#3b8290', dark: '#073c46', contrastText: '#ffffff' }
const ink = '#14212b'
const muted = '#526170'
const line = '#dde3e8'
const canvas = '#f5f7f9'

export const theme = createTheme({
  palette: {
    mode: 'light',
    primary: teal,
    secondary: { main: '#35506b', contrastText: '#ffffff' },
    error: { main: '#b42318', light: '#fdecea', dark: '#8a1a12' },
    warning: { main: '#b54708', light: '#fef4e6' },
    success: { main: '#067647', light: '#e7f6ee' },
    info: { main: '#175cd3', light: '#eaf1fd' },
    text: { primary: ink, secondary: muted },
    background: { default: canvas, paper: '#ffffff' },
    divider: line,
  },
  shape: { borderRadius: 10 },
  typography: {
    fontFamily: '"Inter", "Segoe UI", system-ui, -apple-system, sans-serif',
    h1: { fontSize: '2.25rem', fontWeight: 700, letterSpacing: '-0.02em', lineHeight: 1.2 },
    h2: { fontSize: '1.75rem', fontWeight: 700, letterSpacing: '-0.015em', lineHeight: 1.25 },
    h3: { fontSize: '1.375rem', fontWeight: 650, letterSpacing: '-0.01em' },
    h4: { fontSize: '1.125rem', fontWeight: 650 },
    h5: { fontSize: '1rem', fontWeight: 650 },
    h6: { fontSize: '0.9375rem', fontWeight: 650 },
    subtitle1: { fontWeight: 600 },
    subtitle2: { fontWeight: 600, color: muted },
    body1: { fontSize: '0.9688rem', lineHeight: 1.6 },
    body2: { fontSize: '0.875rem', lineHeight: 1.55 },
    button: { textTransform: 'none', fontWeight: 600, letterSpacing: 0 },
    overline: { fontWeight: 700, letterSpacing: '0.08em', fontSize: '0.7rem' },
  },
  components: {
    MuiCssBaseline: {
      styleOverrides: {
        body: { backgroundColor: canvas },
        'a:focus-visible, button:focus-visible': { outline: `3px solid ${alpha(teal.main, 0.45)}`, outlineOffset: 2 },
      },
    },
    MuiButton: {
      defaultProps: { disableElevation: true },
      styleOverrides: {
        root: { borderRadius: 8, paddingInline: 16 },
        sizeLarge: { paddingBlock: 10, fontSize: '0.975rem' },
      },
    },
    MuiPaper: {
      defaultProps: { elevation: 0 },
      styleOverrides: { root: { backgroundImage: 'none' }, outlined: { borderColor: line } },
    },
    MuiCard: {
      defaultProps: { variant: 'outlined' },
      styleOverrides: { root: { borderColor: line, borderRadius: 12 } },
    },
    MuiChip: {
      styleOverrides: { root: { fontWeight: 600, borderRadius: 6 }, sizeSmall: { height: 24 } },
    },
    MuiTextField: { defaultProps: { fullWidth: true } },
    MuiOutlinedInput: {
      styleOverrides: { root: { backgroundColor: '#fff' }, notchedOutline: { borderColor: '#c9d2da' } },
    },
    MuiAlert: {
      styleOverrides: { root: { borderRadius: 10, alignItems: 'flex-start' }, message: { width: '100%' } },
    },
    MuiTableCell: {
      styleOverrides: {
        head: { fontWeight: 650, color: muted, fontSize: '0.8rem', textTransform: 'uppercase', letterSpacing: '0.04em' },
      },
    },
    MuiAppBar: {
      defaultProps: { elevation: 0, color: 'inherit' },
      styleOverrides: { root: { borderBottom: `1px solid ${line}`, backgroundColor: '#ffffff' } },
    },
    // describeChild: the tooltip becomes an aria-description, so a link/chip keeps its visible text as its accessible name.
    MuiTooltip: { defaultProps: { arrow: true, describeChild: true } },
    MuiLink: { defaultProps: { underline: 'hover' } },
  },
})
