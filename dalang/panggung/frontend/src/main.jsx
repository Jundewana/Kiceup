import React from 'react'
import { createRoot } from 'react-dom/client'
import '@fontsource-variable/host-grotesk/index.css'
import '@fontsource/atkinson-hyperlegible-mono/400.css'
import '@fontsource/atkinson-hyperlegible-mono/700.css'
import './styles.css'
import App from './App.jsx'

createRoot(document.getElementById('root')).render(<App />)
