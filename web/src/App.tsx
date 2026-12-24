import { Route, Routes } from 'react-router-dom'
import { AppShell } from './components/AppShell'
import { Alarms } from './screens/Alarms'
import { Activity } from './screens/Activity'
import { DataSync } from './screens/DataSync'
import { HealthRecord } from './screens/HealthRecord'
import { Heart } from './screens/Heart'
import { History } from './screens/History'
import { Journal } from './screens/Journal'
import { Live } from './screens/Live'
import { Reports } from './screens/Reports'
import { Recovery } from './screens/Recovery'
import { Science } from './screens/Science'
import { Sleep } from './screens/Sleep'
import { Today } from './screens/Today'
import { Trends } from './screens/Trends'
import { EmptyState } from './components/states'

export default function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<Today />} />
        <Route path="live" element={<Live />} />
        <Route path="sleep" element={<Sleep />} />
        <Route path="heart" element={<Heart />} />
        <Route path="recovery" element={<Recovery />} />
        <Route path="activity" element={<Activity />} />
        <Route path="trends" element={<Trends />} />
        <Route path="history" element={<History />} />
        <Route path="journal" element={<Journal />} />
        <Route path="health-record" element={<HealthRecord />} />
        <Route path="alarms" element={<Alarms />} />
        <Route path="reports" element={<Reports />} />
        <Route path="science" element={<Science />} />
        <Route path="data" element={<DataSync />} />
        <Route path="*" element={<EmptyState title="Page not found" art="search">There is nothing at this address.</EmptyState>} />
      </Route>
    </Routes>
  )
}
