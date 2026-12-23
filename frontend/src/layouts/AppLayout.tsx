import LocalHospitalIcon from '@mui/icons-material/LocalHospital'
import MenuIcon from '@mui/icons-material/Menu'
import {
  AppBar,
  Avatar,
  Box,
  Button,
  Container,
  Divider,
  Drawer,
  IconButton,
  List,
  ListItemButton,
  ListItemText,
  Menu,
  MenuItem,
  Stack,
  Toolbar,
  Typography,
} from '@mui/material'
import { useState } from 'react'
import { Link as RouterLink, NavLink, Outlet, useNavigate } from 'react-router'
import { useAuth } from '../hooks/useAuth'
import type { Role } from '../types/api'

interface NavItem {
  to: string
  label: string
  end?: boolean
}

const NAV: Record<Role | 'GUEST', NavItem[]> = {
  GUEST: [
    { to: '/guidance', label: 'Health guidance' },
    { to: '/hospitals', label: 'Find hospitals' },
    { to: '/safety', label: 'Safety & about' },
  ],
  PATIENT: [
    { to: '/dashboard', label: 'Dashboard' },
    { to: '/guidance', label: 'Health guidance' },
    { to: '/hospitals', label: 'Find hospitals' },
    { to: '/appointments', label: 'My appointments' },
  ],
  HOSPITAL_STAFF: [
    { to: '/staff', label: 'Overview', end: true },
    { to: '/staff/queue', label: 'Queue' },
    { to: '/staff/appointments', label: 'Appointments' },
    { to: '/staff/slots', label: 'Availability' },
    { to: '/staff/doctors', label: 'Doctors' },
  ],
  ADMIN: [
    { to: '/admin', label: 'Overview', end: true },
    { to: '/admin/hospitals', label: 'Hospitals' },
    { to: '/admin/users', label: 'Staff & users' },
    { to: '/admin/specialties', label: 'Specialties' },
    { to: '/admin/operations', label: 'Operations' },
    { to: '/admin/import', label: 'Import audit' },
  ],
}

export function AppLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [drawerOpen, setDrawerOpen] = useState(false)
  const [menuAnchor, setMenuAnchor] = useState<HTMLElement | null>(null)
  const items = NAV[user?.role ?? 'GUEST']

  const handleLogout = async () => {
    setMenuAnchor(null)
    // Leave any protected page first, otherwise its route guard redirects to /login.
    navigate('/', { replace: true })
    await logout()
  }

  const roleLabel = user?.role === 'HOSPITAL_STAFF' ? 'Hospital staff' : user?.role === 'ADMIN' ? 'Administrator' : 'Patient'

  return (
    <Box sx={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
      <Box
        component="a"
        href="#main"
        sx={{
          position: 'absolute', left: -9999, top: 8, zIndex: 2000, px: 2, py: 1, borderRadius: 1,
          bgcolor: 'primary.main', color: '#fff', '&:focus': { left: 8 },
        }}
      >
        Skip to content
      </Box>
      <AppBar position="sticky">
        <Container maxWidth="lg">
          <Toolbar disableGutters sx={{ gap: 2, minHeight: { xs: 60, md: 68 } }}>
            <IconButton sx={{ display: { md: 'none' } }} edge="start" aria-label="Open navigation" onClick={() => setDrawerOpen(true)}>
              <MenuIcon />
            </IconButton>
            <Stack
              component={RouterLink}
              to="/"
              direction="row"
              spacing={1}
              sx={{ alignItems: 'center', color: 'text.primary', textDecoration: 'none', mr: 2 }}
            >
              <Box sx={{ width: 32, height: 32, borderRadius: 2, bgcolor: 'primary.main', display: 'grid', placeItems: 'center' }}>
                <LocalHospitalIcon sx={{ color: '#fff', fontSize: 20 }} aria-hidden />
              </Box>
              <Box>
                <Typography sx={{ fontWeight: 750, lineHeight: 1.1, fontSize: '1.05rem' }}>CarePath</Typography>
                <Typography variant="caption" sx={{ color: 'text.secondary', lineHeight: 1 }}>
                  Patiala
                </Typography>
              </Box>
            </Stack>
            <Stack component="nav" aria-label="Main" direction="row" spacing={0.5} sx={{ display: { xs: 'none', md: 'flex' }, flexGrow: 1 }}>
              {items.map((item) => (
                <Button
                  key={item.to}
                  component={NavLink}
                  to={item.to}
                  end={item.end}
                  color="inherit"
                  sx={{
                    color: 'text.secondary',
                    '&.active': { color: 'primary.main', bgcolor: 'rgba(11,85,99,0.08)' },
                  }}
                >
                  {item.label}
                </Button>
              ))}
            </Stack>
            <Box sx={{ flexGrow: { xs: 1, md: 0 } }} />
            {user ? (
              <>
                <Button
                  color="inherit"
                  onClick={(e) => setMenuAnchor(e.currentTarget)}
                  aria-haspopup="menu"
                  aria-controls={menuAnchor ? 'account-menu' : undefined}
                  startIcon={<Avatar sx={{ width: 28, height: 28, bgcolor: 'secondary.main', fontSize: 14 }}>{user.full_name.charAt(0)}</Avatar>}
                  sx={{ color: 'text.primary' }}
                >
                  <Box sx={{ display: { xs: 'none', sm: 'block' }, textAlign: 'left' }}>
                    <Typography variant="body2" sx={{ fontWeight: 600, lineHeight: 1.2 }}>
                      {user.full_name}
                    </Typography>
                    <Typography variant="caption" color="text.secondary">
                      {roleLabel}
                    </Typography>
                  </Box>
                </Button>
                <Menu id="account-menu" anchorEl={menuAnchor} open={!!menuAnchor} onClose={() => setMenuAnchor(null)}>
                  <MenuItem component={RouterLink} to="/profile" onClick={() => setMenuAnchor(null)}>
                    Profile
                  </MenuItem>
                  <MenuItem component={RouterLink} to="/safety" onClick={() => setMenuAnchor(null)}>
                    Safety & about
                  </MenuItem>
                  <Divider />
                  <MenuItem onClick={handleLogout}>Sign out</MenuItem>
                </Menu>
              </>
            ) : (
              <Stack direction="row" spacing={1}>
                <Button component={RouterLink} to="/login" color="inherit">
                  Sign in
                </Button>
                <Button component={RouterLink} to="/register" variant="contained">
                  Create account
                </Button>
              </Stack>
            )}
          </Toolbar>
        </Container>
      </AppBar>

      <Drawer open={drawerOpen} onClose={() => setDrawerOpen(false)}>
        <Box sx={{ width: 270 }} role="navigation" aria-label="Main">
          <Typography sx={{ px: 2, py: 2, fontWeight: 700 }}>CarePath Patiala</Typography>
          <Divider />
          <List>
            {items.map((item) => (
              <ListItemButton key={item.to} component={NavLink} to={item.to} end={item.end} onClick={() => setDrawerOpen(false)}
                sx={{ '&.active': { bgcolor: 'rgba(11,85,99,0.08)', color: 'primary.main' } }}>
                <ListItemText primary={item.label} />
              </ListItemButton>
            ))}
            {user?.role !== 'PATIENT' && user && (
              <ListItemButton component={NavLink} to="/hospitals" onClick={() => setDrawerOpen(false)}>
                <ListItemText primary="Public directory" />
              </ListItemButton>
            )}
          </List>
        </Box>
      </Drawer>

      <Box component="main" id="main" sx={{ flexGrow: 1, py: { xs: 3, md: 5 } }}>
        <Container maxWidth="lg">
          <Outlet />
        </Container>
      </Box>

      <Box component="footer" sx={{ borderTop: 1, borderColor: 'divider', bgcolor: '#fff', py: 3, mt: 4 }}>
        <Container maxWidth="lg">
          <Stack direction={{ xs: 'column', md: 'row' }} spacing={2} sx={{ justifyContent: 'space-between' }}>
            <Typography variant="body2" color="text.secondary" sx={{ maxWidth: 720 }}>
              CarePath gives navigation guidance, not a diagnosis, and does not replace a clinician. In an emergency call{' '}
              <strong>112</strong> or <strong>108</strong> (ambulance), or go to the nearest emergency department. Hospital details
              reflect the imported directory and may be incomplete; please confirm with the hospital.
            </Typography>
            <Stack direction="row" spacing={2}>
              <Button component={RouterLink} to="/safety" size="small">
                Safety & data
              </Button>
              <Button component={RouterLink} to="/hospitals" size="small">
                Directory
              </Button>
            </Stack>
          </Stack>
        </Container>
      </Box>
    </Box>
  )
}
