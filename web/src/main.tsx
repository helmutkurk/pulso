import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import 'uplot/dist/uPlot.min.css'
import './styles/tokens.css'
import './styles/global.css'
import App from './App.tsx'
import { watchDesktopTheme } from './lib/omarchyTheme'
import { applyStoredTheme } from './lib/theme'

applyStoredTheme()
watchDesktopTheme()

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </StrictMode>,
)
