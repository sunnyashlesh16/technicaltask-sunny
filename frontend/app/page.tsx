'use client'

import { useState, useEffect } from 'react'
import Dashboard from './components/Dashboard'
import ChatInterface from './components/ChatInterface'
import AlertsPanel from './components/AlertsPanel'
import Sidebar from './components/Sidebar'

export default function Home() {
  const [activeView, setActiveView] = useState<'dashboard' | 'chat' | 'alerts'>('dashboard')
  const [alerts, setAlerts] = useState([])
  const [stats, setStats] = useState({
    total_plans: 0,
    total_invoices: 0,
    total_alerts: 0,
    high_severity_alerts: 0,
    medium_severity_alerts: 0,
    low_severity_alerts: 0
  })


const fetchAlerts = async () => {
  try {
    const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/alerts`);
    const data = await response.json();
    return data; // <-- return the alerts
  } catch (error) {
    console.error('Error fetching alerts:', error);
    return []; // fail gracefully
  }
};

const fetchStats = async () => {
  try {
    const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/stats`);
    const data = await response.json();
    return data; // <-- return the stats
  } catch (error) {
    console.error('Error fetching stats:', error);
    return {}; // fail gracefully
  }
};
  useEffect(() => {
  const fetchData = async () => {
    try {
      const alertsData = await fetchAlerts()
      setAlerts(alertsData)

      const statsData = await fetchStats()
      setStats(statsData)
    } catch (error) {
      console.error('Error fetching data:', error)
    }
  }

  fetchData()
}, [])

  return (
    <div className="flex h-screen bg-gray-50">
      <Sidebar activeView={activeView} setActiveView={setActiveView} />
      
      <main className="flex-1 overflow-auto">
        <div className="p-8">
          <header className="mb-8">
            <h1 className="text-3xl font-bold text-gray-900">Financial Detective</h1>
            <p className="text-gray-600 mt-2">AI-powered revenue leakage detection and resolution</p>
          </header>

          {activeView === 'dashboard' && (
            <Dashboard stats={stats} alerts={alerts} />
          )}

          {activeView === 'chat' && (
            <ChatInterface onAlertsUpdate={fetchAlerts} />
          )}

          {activeView === 'alerts' && (
            <AlertsPanel alerts={alerts} onRefresh={fetchAlerts} />
          )}
        </div>
      </main>
    </div>
  )
}