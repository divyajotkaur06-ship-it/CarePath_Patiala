import EmergencyOutlinedIcon from '@mui/icons-material/EmergencyOutlined'
import LockOutlinedIcon from '@mui/icons-material/LockOutlined'
import { Alert, Box, Button, Chip, Paper, Stack, TextField, Typography } from '@mui/material'
import { useMutation } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { PageHeader } from '../../components/common'
import { guidanceApi } from '../../services/endpoints'
import { errorMessage } from '../../utils/errors'
import { saveGuidance } from './guidanceStore'

const EXAMPLES = [
  'I have knee pain that becomes worse when I walk',
  'Itchy red rash on both arms for a week',
  'Blurred vision and eye strain while reading',
  'Burning sensation while urinating',
  'My 5 year old has a fever and cough',
  'Toothache and swollen gums',
]
const MAX = 1000

export function GuidancePage() {
  const navigate = useNavigate()
  const [text, setText] = useState('')
  const [touched, setTouched] = useState(false)
  const mutation = useMutation({
    mutationFn: guidanceApi.analyse,
    onSuccess: (result) => {
      saveGuidance(result)
      navigate('/guidance/results', { state: { result } })
    },
  })
  const tooShort = text.trim().length < 3
  const submit = (e: FormEvent) => {
    e.preventDefault()
    setTouched(true)
    if (!tooShort) mutation.mutate(text.trim())
  }

  return (
    <Box sx={{ maxWidth: 820 }}>
      <PageHeader
        overline="Health guidance"
        title="What are you experiencing?"
        subtitle="Describe your symptoms in your own words. You will get guidance on which type of department may be appropriate, and hospitals that list it. This is not a diagnosis."
      />
      <Alert severity="error" icon={<EmergencyOutlinedIcon />} sx={{ mb: 3 }}>
        If you have severe difficulty breathing, chest pain, heavy bleeding, a seizure, fainting, stroke signs, a severe allergic
        reaction or thoughts of self-harm, <strong>call 112 or 108 now</strong> instead of using this form.
      </Alert>
      <Paper component="form" onSubmit={submit} variant="outlined" sx={{ p: { xs: 2, sm: 3 } }} noValidate>
        <TextField
          label="Describe your symptoms"
          placeholder="For example: pain in my right knee for two weeks, worse when climbing stairs"
          multiline
          minRows={5}
          value={text}
          onChange={(e) => setText(e.target.value.slice(0, MAX))}
          onBlur={() => setTouched(true)}
          error={touched && tooShort}
          helperText={touched && tooShort ? 'Please describe your symptoms in a few words.' : `${text.length}/${MAX} characters`}
          slotProps={{ htmlInput: { maxLength: MAX, 'aria-describedby': 'privacy-note' } }}
        />
        <Typography variant="body2" color="text.secondary" sx={{ mt: 2, mb: 1 }}>
          Examples:
        </Typography>
        <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1 }}>
          {EXAMPLES.map((ex) => (
            <Chip key={ex} label={ex} variant="outlined" onClick={() => setText(ex)} />
          ))}
        </Box>
        {mutation.isError && (
          <Alert severity="error" sx={{ mt: 2 }}>
            {errorMessage(mutation.error)}
          </Alert>
        )}
        <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} sx={{ mt: 3, alignItems: { sm: 'center' }, justifyContent: 'space-between' }}>
          <Stack direction="row" spacing={1} id="privacy-note" sx={{ alignItems: 'center', color: 'text.secondary' }}>
            <LockOutlinedIcon fontSize="small" aria-hidden />
            <Typography variant="caption">Your description is used only to generate this guidance. It is not saved.</Typography>
          </Stack>
          <Button type="submit" variant="contained" size="large" disabled={mutation.isPending}>
            {mutation.isPending ? 'Checking…' : 'Get guidance'}
          </Button>
        </Stack>
      </Paper>
    </Box>
  )
}
