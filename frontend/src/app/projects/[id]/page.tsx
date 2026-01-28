'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { useParams } from 'next/navigation'
import { useQuery } from '@tanstack/react-query'
import api, { VideoStatus } from '@/lib/api'

export default function ProjectDetailPage() {
  const params = useParams()
  const jobId = params.id as string
  const [pollInterval, setPollInterval] = useState<number | false>(2000)

  const { data: status, error, isLoading } = useQuery({
    queryKey: ['video-status', jobId],
    queryFn: () => api.getVideoStatus(jobId),
    refetchInterval: pollInterval,
    retry: 3,
  })

  // Stop polling when completed or failed
  useEffect(() => {
    if (status?.status === 'completed' || status?.status === 'failed') {
      setPollInterval(false)
    }
  }, [status?.status])

  const getStatusColor = (status?: string) => {
    switch (status) {
      case 'completed':
        return 'text-green-600 bg-green-100'
      case 'failed':
        return 'text-red-600 bg-red-100'
      case 'processing':
        return 'text-blue-600 bg-blue-100'
      default:
        return 'text-gray-600 bg-gray-100'
    }
  }

  const getStatusIcon = (status?: string) => {
    switch (status) {
      case 'completed':
        return '✓'
      case 'failed':
        return '✗'
      case 'processing':
        return '⟳'
      default:
        return '○'
    }
  }

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <header className="bg-white border-b border-gray-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
          <div className="flex justify-between items-center">
            <Link href="/" className="text-2xl font-bold text-gray-900">
              UGCForge
            </Link>
            <nav className="flex gap-4">
              <Link
                href="/dashboard"
                className="text-gray-600 hover:text-gray-900"
              >
                Dashboard
              </Link>
            </nav>
          </div>
        </div>
      </header>

      <main className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="mb-8">
          <Link
            href="/dashboard"
            className="text-gray-500 hover:text-gray-700 text-sm flex items-center gap-1"
          >
            ← Back to Dashboard
          </Link>
        </div>

        {isLoading ? (
          <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-8">
            <div className="animate-pulse space-y-4">
              <div className="h-8 bg-gray-200 rounded w-1/3"></div>
              <div className="h-4 bg-gray-200 rounded w-1/2"></div>
              <div className="h-32 bg-gray-200 rounded"></div>
            </div>
          </div>
        ) : error ? (
          <div className="bg-white rounded-xl shadow-sm border border-red-200 p-8">
            <h2 className="text-xl font-bold text-red-600 mb-2">
              Video Not Found
            </h2>
            <p className="text-gray-600 mb-4">
              The video with ID <code className="bg-gray-100 px-2 py-1 rounded">{jobId}</code> was not found.
            </p>
            <p className="text-sm text-gray-500 mb-6">
              This could happen if the server was restarted (jobs are stored in memory).
            </p>
            <Link
              href="/projects/new?type=ugc"
              className="inline-block bg-primary-600 text-white px-6 py-3 rounded-lg font-semibold hover:bg-primary-700 transition"
            >
              Create New Video
            </Link>
          </div>
        ) : (
          <div className="space-y-6">
            {/* Status Card */}
            <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-6">
              <div className="flex items-center justify-between mb-6">
                <h1 className="text-2xl font-bold text-gray-900">
                  Video Generation
                </h1>
                <span
                  className={`px-3 py-1 rounded-full text-sm font-medium ${getStatusColor(
                    status?.status
                  )}`}
                >
                  {getStatusIcon(status?.status)} {status?.status}
                </span>
              </div>

              <div className="space-y-4">
                <div>
                  <label className="text-sm text-gray-500">Job ID</label>
                  <p className="font-mono text-gray-900">{jobId}</p>
                </div>

                {status?.current_step && (
                  <div>
                    <label className="text-sm text-gray-500">Current Step</label>
                    <p className="text-gray-900">{status.current_step}</p>
                  </div>
                )}

                {/* Progress Bar */}
                <div>
                  <div className="flex justify-between text-sm mb-1">
                    <span className="text-gray-500">Progress</span>
                    <span className="text-gray-900 font-medium">
                      {Math.round(status?.progress || 0)}%
                    </span>
                  </div>
                  <div className="w-full bg-gray-200 rounded-full h-3">
                    <div
                      className={`h-3 rounded-full transition-all duration-500 ${
                        status?.status === 'completed'
                          ? 'bg-green-500'
                          : status?.status === 'failed'
                          ? 'bg-red-500'
                          : 'bg-blue-500'
                      }`}
                      style={{ width: `${status?.progress || 0}%` }}
                    ></div>
                  </div>
                </div>
              </div>
            </div>

            {/* Error Display */}
            {status?.status === 'failed' && status.error && (
              <div className="bg-red-50 border border-red-200 rounded-xl p-6">
                <h3 className="text-lg font-semibold text-red-800 mb-2">
                  Generation Failed
                </h3>
                <p className="text-red-700 font-mono text-sm whitespace-pre-wrap">
                  {status.error}
                </p>
                <div className="mt-4">
                  <Link
                    href="/projects/new?type=ugc"
                    className="inline-block bg-red-600 text-white px-4 py-2 rounded-lg font-medium hover:bg-red-700 transition"
                  >
                    Try Again
                  </Link>
                </div>
              </div>
            )}

            {/* Video Preview */}
            {status?.status === 'completed' && status.video_url && (
              <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-6">
                <h2 className="text-xl font-bold text-gray-900 mb-4">
                  Your Video
                </h2>
                <div className="aspect-[9/16] max-w-sm mx-auto bg-black rounded-lg overflow-hidden">
                  <video
                    src={`http://localhost:8000${status.video_url}`}
                    controls
                    className="w-full h-full object-contain"
                  />
                </div>
                <div className="mt-6 flex justify-center gap-4">
                  <a
                    href={`http://localhost:8000${status.video_url}`}
                    download
                    className="bg-primary-600 text-white px-6 py-3 rounded-lg font-semibold hover:bg-primary-700 transition"
                  >
                    Download Video
                  </a>
                  <Link
                    href="/projects/new?type=ugc"
                    className="border border-gray-300 text-gray-700 px-6 py-3 rounded-lg font-semibold hover:bg-gray-50 transition"
                  >
                    Create Another
                  </Link>
                </div>
              </div>
            )}

            {/* Processing Animation */}
            {status?.status === 'processing' && (
              <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-8 text-center">
                <div className="inline-block animate-spin rounded-full h-12 w-12 border-4 border-primary-600 border-t-transparent mb-4"></div>
                <h3 className="text-lg font-semibold text-gray-900">
                  Generating your video...
                </h3>
                <p className="text-gray-500 mt-2">
                  This may take a few minutes depending on the length of your script.
                </p>
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  )
}
