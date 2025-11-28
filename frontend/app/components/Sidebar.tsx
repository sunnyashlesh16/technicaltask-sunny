'use client'

import { HomeIcon, ChatBubbleLeftRightIcon, ExclamationTriangleIcon } from '@heroicons/react/24/outline'

interface SidebarProps {
  activeView: 'dashboard' | 'chat' | 'alerts'
  setActiveView: (view: 'dashboard' | 'chat' | 'alerts') => void
}

export default function Sidebar({ activeView, setActiveView }: SidebarProps) {
  const navigation = [
    { name: 'Dashboard', icon: HomeIcon, view: 'dashboard' as const },
    { name: 'Chat', icon: ChatBubbleLeftRightIcon, view: 'chat' as const },
    { name: 'Alerts', icon: ExclamationTriangleIcon, view: 'alerts' as const },
  ]

  return (
    <div className="w-64 bg-gray-900 text-white">
      <div className="p-6">
        <h2 className="text-2xl font-bold">💰 FinDetective</h2>
      </div>
      
      <nav className="mt-6">
        {navigation.map((item) => {
          const Icon = item.icon
          const isActive = activeView === item.view
          
          return (
            <button
              key={item.name}
              onClick={() => setActiveView(item.view)}
              className={`w-full flex items-center px-6 py-3 text-left transition-colors ${
                isActive
                  ? 'bg-gray-800 text-white border-l-4 border-blue-500'
                  : 'text-gray-300 hover:bg-gray-800 hover:text-white'
              }`}
            >
              <Icon className="h-6 w-6 mr-3" />
              <span className="font-medium">{item.name}</span>
            </button>
          )
        })}
      </nav>

      <div className="absolute bottom-0 w-64 p-6 border-t border-gray-800">
        <p className="text-sm text-gray-400">
          Powered by Gemini AI
        </p>
      </div>
    </div>
  )
}