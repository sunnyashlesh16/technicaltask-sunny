'use client'

import { useState } from 'react'
import { format } from 'date-fns'

interface Alert {
  alert_id: string
  severity: string
  plan_id: string
  customer_name: string
  issue_type: string
  description: string
  expected_amount: number
  actual_amount: number
  currency: string
  detected_at: string
  status: string
}

interface AlertsPanelProps {
  alerts: Alert[]
  onRefresh: () => void
}

export default function AlertsPanel({ alerts, onRefresh }: AlertsPanelProps) {
  const [filterSeverity, setFilterSeverity] = useState<string>('all')
  const [filterStatus, setFilterStatus] = useState<string>('all')

  const filteredAlerts = alerts.filter(alert => {
    const severityMatch = filterSeverity === 'all' || alert.severity === filterSeverity
    const statusMatch = filterStatus === 'all' || alert.status === filterStatus
    return severityMatch && statusMatch
  })

  const getSeverityColor = (severity: string) => {
    switch (severity) {
      case 'high':
        return 'bg-red-100 text-red-800 border-red-300'
      case 'medium':
        return 'bg-yellow-100 text-yellow-800 border-yellow-300'
      case 'low':
        return 'bg-green-100 text-green-800 border-green-300'
      default:
        return 'bg-gray-100 text-gray-800 border-gray-300'
    }
  }

  const getIssueTypeIcon = (issueType: string) => {
    switch (issueType) {
      case 'missing_invoice':
        return '📭'
      case 'overbilling':
        return '💰'
      case 'underbilling':
        return '📉'
      case 'currency_mismatch':
        return '💱'
      default:
        return '⚠️'
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-gray-900">Revenue Leakage Alerts</h2>
          <p className="text-gray-600 mt-1">
            {filteredAlerts.length} alert{filteredAlerts.length !== 1 ? 's' : ''} found
          </p>
        </div>
        <button
          onClick={onRefresh}
          className="px-4 py-2 bg-blue-500 text-white rounded-lg hover:bg-blue-600 transition-colors"
        >
          🔄 Refresh
        </button>
      </div>

      {/* Filters */}
      <div className="bg-white rounded-lg shadow p-4">
        <div className="flex space-x-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Severity
            </label>
            <select
              value={filterSeverity}
              onChange={(e) => setFilterSeverity(e.target.value)}
              className="px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 text-gray-900"
            >
              <option value="all">All</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Status
            </label>
            <select
              value={filterStatus}
              onChange={(e) => setFilterStatus(e.target.value)}
              className="px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 text-gray-900"
            >
              <option value="all">All</option>
              <option value="open">Open</option>
              <option value="investigating">Investigating</option>
              <option value="resolved">Resolved</option>
            </select>
          </div>
        </div>
      </div>

      {/* Alerts List */}
      <div className="space-y-4">
        {filteredAlerts.length === 0 ? (
          <div className="bg-white rounded-lg shadow p-12 text-center">
            <div className="text-6xl mb-4">✅</div>
            <h3 className="text-xl font-semibold text-gray-900 mb-2">No Alerts Found</h3>
            <p className="text-gray-600">
              {filterSeverity !== 'all' || filterStatus !== 'all'
                ? 'Try adjusting your filters'
                : 'All billing plans are in good standing'}
            </p>
          </div>
        ) : (
          filteredAlerts.map((alert) => (
            <div
              key={alert.alert_id}
              className={`bg-white rounded-lg shadow-md border-l-4 ${
                alert.severity === 'high' ? 'border-red-500' :
                alert.severity === 'medium' ? 'border-yellow-500' :
                'border-green-500'
              } p-6 hover:shadow-lg transition-shadow`}
            >
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  <div className="flex items-center space-x-3 mb-2">
                    <span className="text-2xl">{getIssueTypeIcon(alert.issue_type)}</span>
                    <div>
                      <h3 className="text-lg font-semibold text-gray-900">
                        {alert.customer_name}
                      </h3>
                      <p className="text-sm text-gray-500">Plan ID: {alert.plan_id}</p>
                    </div>
                  </div>

                  <p className="text-gray-700 mb-4">{alert.description}</p>

                  <div className="grid grid-cols-2 gap-4 mb-4">
                    <div>
                      <p className="text-xs text-gray-500">Expected Amount</p>
                      <p className="text-lg font-semibold text-gray-900">
                        {alert.expected_amount.toLocaleString()} {alert.currency}
                      </p>
                    </div>
                    <div>
                      <p className="text-xs text-gray-500">Actual Amount</p>
                      <p className="text-lg font-semibold text-gray-900">
                        {alert.actual_amount.toLocaleString()} {alert.currency}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center space-x-2 text-sm text-gray-500">
                    <span>📅 Detected: {format(new Date(alert.detected_at), 'MMM dd, yyyy HH:mm')}</span>
                  </div>
                </div>

                <div className="flex flex-col items-end space-y-2">
                  <span className={`px-3 py-1 rounded-full text-sm font-medium ${getSeverityColor(alert.severity)}`}>
                    {alert.severity.toUpperCase()}
                  </span>
                  <span className="px-3 py-1 rounded-full text-sm font-medium bg-blue-100 text-blue-800">
                    {alert.status.replace('_', ' ').toUpperCase()}
                  </span>
                  <button className="mt-4 px-4 py-2 bg-blue-500 text-white rounded hover:bg-blue-600 transition-colors text-sm">
                    Investigate
                  </button>
                </div>
              </div>
            </div>
          ))
        )}
      </div>

      {/* Summary Stats */}
      {filteredAlerts.length > 0 && (
        <div className="bg-white rounded-lg shadow p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Alert Summary</h3>
          <div className="grid grid-cols-3 gap-4">
            <div className="text-center">
              <div className="text-3xl font-bold text-red-600">
                {filteredAlerts.filter(a => a.severity === 'high').length}
              </div>
              <div className="text-sm text-gray-600">High Severity</div>
            </div>
            <div className="text-center">
              <div className="text-3xl font-bold text-yellow-600">
                {filteredAlerts.filter(a => a.severity === 'medium').length}
              </div>
              <div className="text-sm text-gray-600">Medium Severity</div>
            </div>
            <div className="text-center">
              <div className="text-3xl font-bold text-green-600">
                {filteredAlerts.filter(a => a.severity === 'low').length}
              </div>
              <div className="text-sm text-gray-600">Low Severity</div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}