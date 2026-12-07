import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { ConfigProvider } from 'antd'
import App from './App.tsx'
import 'antd/dist/reset.css';
import './index.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ConfigProvider theme={{
      token: {
        colorPrimary: '#9b6619',
        colorText: '#30261c',
        colorBgElevated: '#fffdf8',
        colorBorder: '#d8cbb8',
        borderRadius: 8,
      },
    }}>
      <App />
    </ConfigProvider>
  </StrictMode>,
)
