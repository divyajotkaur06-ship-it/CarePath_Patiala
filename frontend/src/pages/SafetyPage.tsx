import { Alert, AlertTitle, Box, Button, Paper, Stack, Typography } from '@mui/material'
import type { ReactNode } from 'react'
import { PageHeader } from '../components/common'

function Block({ title, children }: { title: string; children: ReactNode }) {
  return (
    <Paper variant="outlined" sx={{ p: 3 }}>
      <Typography variant="h4" component="h2" sx={{ mb: 1 }}>
        {title}
      </Typography>
      <Box sx={{ '& p': { mt: 0, mb: 1 }, '& ul': { pl: 2.5, my: 0 }, '& li': { mb: 0.5 } }}>{children}</Box>
    </Paper>
  )
}

export function SafetyPage() {
  return (
    <>
      <PageHeader
        overline="Safety & about"
        title="How CarePath works, and its limits"
        subtitle="CarePath is a navigation and appointment tool. It is not a medical device and does not diagnose disease."
      />
      <Stack spacing={2.5}>
        <Alert severity="error" variant="outlined">
          <AlertTitle>In an emergency, do not use online booking</AlertTitle>
          Call <strong>112</strong> (national emergency) or <strong>108</strong> (ambulance), or go to the nearest emergency
          department. For thoughts of self-harm you can also call Tele-MANAS on <strong>14416</strong>.
          <Stack direction="row" spacing={1} sx={{ mt: 1.5 }}>
            <Button href="tel:112" variant="contained" color="error" size="small">Call 112</Button>
            <Button href="tel:108" variant="outlined" color="error" size="small">Call 108</Button>
          </Stack>
        </Alert>
        <Box sx={{ display: 'grid', gap: 2.5, gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' } }}>
          <Block title="Guidance is not a diagnosis">
            <p>
              When you describe symptoms, CarePath suggests which <em>type of department</em> may be appropriate to consult. It never
              names a disease, never predicts one, and never recommends treatment. Only a clinician who assesses you can do that.
            </p>
          </Block>
          <Block title="Emergency screening runs first">
            <p>
              Before any routing, your description is checked against a fixed, reviewed list of urgent warning signs (for example
              severe breathing difficulty, chest pain, heavy bleeding, seizures, stroke signs, severe allergic reactions, serious
              injuries and self-harm). If any match, routine booking is not offered as the main action.
            </p>
            <p>This screen is deliberately cautious and may sometimes flag something that turns out not to be urgent.</p>
          </Block>
          <Block title="How certainty is shown">
            <ul>
              <li><strong>Clear match</strong>: your description strongly matches one department.</li>
              <li><strong>Possible match</strong>: more than one department is plausible; a few options are shown.</li>
              <li><strong>Uncertain</strong>: limited detail. A general clinical assessment (General Medicine) is suggested.</li>
            </ul>
            <p>These are simple categories, not percentages. No accuracy figures are claimed.</p>
          </Block>
          <Block title="Where hospital information comes from">
            <p>
              Hospital names, categories, listed departments, addresses and telephone numbers come from a Patiala hospital
              directory workbook, imported without inventing anything. Some entries are incomplete; missing fields are shown as “not
              listed”, and a source link appears only when the directory has one.
            </p>
            <p>
              The directory does not include individual doctors, fees, ratings, distances, bed availability or waiting times, so
              CarePath does not show them.
            </p>
          </Block>
          <Block title="Appointments, slots and tokens">
            <p>
              Appointment slots are created inside this application by authorised hospital staff. In this development build,
              slots are clearly labelled <strong>Demo slot</strong> and are not published by the hospitals. A digital token is issued
              when you check in on the day of your appointment. The queue shows your position, not a predicted waiting time.
            </p>
          </Block>
          <Block title="Your privacy">
            <ul>
              <li>Symptom descriptions are used only to produce guidance. They are not saved to your account or written to logs.</li>
              <li>An account needs only your name, email and (optionally) a phone number.</li>
              <li>Hospital staff see the appointments for their own hospital only.</li>
            </ul>
          </Block>
        </Box>
      </Stack>
    </>
  )
}
