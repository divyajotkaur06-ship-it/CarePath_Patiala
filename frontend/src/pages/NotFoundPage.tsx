import { Button } from '@mui/material'
import { Link as RouterLink } from 'react-router'
import { EmptyState } from '../components/common'

export function NotFoundPage() {
  return (
    <EmptyState
      title="Page not found"
      description="The page you were looking for does not exist or has moved."
      action={
        <Button component={RouterLink} to="/" variant="contained">
          Go to home
        </Button>
      }
    />
  )
}
