'use client'

import { useState } from 'react'
import Link from 'next/link'
import { useRouter, useSearchParams } from 'next/navigation'
import { useQuery, useMutation } from '@tanstack/react-query'
import api, { VideoGenerateRequest } from '@/lib/api'

export default function NewProjectPage() {
  const router = useRouter()
  const searchParams = useSearchParams()
  const projectType = searchParams.get('type') || 'ugc'

  const [script, setScript] = useState('')
  const [selectedAvatar, setSelectedAvatar] = useState<string | null>(null)
  const [selectedVoice, setSelectedVoice] = useState<string | null>(null)
  const [enhanceFace, setEnhanceFace] = useState(true)
  const [enableCaptions, setEnableCaptions] = useState(true)

  const { data: avatars, isLoading: avatarsLoading } = useQuery({
    queryKey: ['avatars'],
    queryFn: () => api.listAvatars(),
  })

  const { data: voices, isLoading: voicesLoading } = useQuery({
    queryKey: ['voices'],
    queryFn: () => api.listVoices(),
  })

  const generateMutation = useMutation({
    mutationFn: (request: VideoGenerateRequest) => api.generateVideo(request),
    onSuccess: (data) => {
      router.push(`/projects/${data.job_id}`)
    },
  })

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()

    if (!script || !selectedAvatar || !selectedVoice) {
      alert('Please fill in all required fields')
      return
    }

    generateMutation.mutate({
      script,
      avatar_id: selectedAvatar,
      voice_id: selectedVoice,
      enhance_face: enhanceFace,
      enable_captions: enableCaptions,
    })
  }

  const wordCount = script.trim().split(/\s+/).filter(Boolean).length
  const estimatedDuration = Math.ceil(wordCount / 2.5) // ~150 wpm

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
          <h1 className="text-3xl font-bold text-gray-900">
            {projectType === 'ugc' ? 'Create UGC Video' : 'Create Slideshow'}
          </h1>
          <p className="text-gray-600 mt-2">
            {projectType === 'ugc'
              ? 'Generate a talking head video from your script'
              : 'Create a TikTok-style slideshow video'}
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-8">
          {/* Script Input */}
          <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
            <label className="block text-lg font-semibold text-gray-900 mb-4">
              Script
            </label>
            <textarea
              value={script}
              onChange={(e) => setScript(e.target.value)}
              rows={6}
              className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
              placeholder="Enter your video script here..."
            />
            <div className="flex justify-between mt-2 text-sm text-gray-500">
              <span>{wordCount} words</span>
              <span>~{estimatedDuration}s estimated</span>
            </div>
          </div>

          {/* Avatar Selection */}
          <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
            <label className="block text-lg font-semibold text-gray-900 mb-4">
              Select Avatar
            </label>
            {avatarsLoading ? (
              <div className="animate-pulse grid grid-cols-3 gap-4">
                {[1, 2, 3].map((i) => (
                  <div key={i} className="h-32 bg-gray-200 rounded-lg"></div>
                ))}
              </div>
            ) : (
              <div className="grid grid-cols-3 gap-4">
                {avatars?.map((avatar) => (
                  <button
                    key={avatar.id}
                    type="button"
                    onClick={() => setSelectedAvatar(avatar.id)}
                    className={`p-4 rounded-lg border-2 text-left transition ${
                      selectedAvatar === avatar.id
                        ? 'border-primary-500 bg-primary-50'
                        : 'border-gray-200 hover:border-gray-300'
                    }`}
                  >
                    <div className="w-16 h-16 bg-gray-200 rounded-full mb-3 mx-auto"></div>
                    <h4 className="font-medium text-gray-900 text-center">
                      {avatar.name}
                    </h4>
                    <p className="text-sm text-gray-500 text-center">
                      {avatar.gender}, {avatar.age_range}
                    </p>
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Voice Selection */}
          <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
            <label className="block text-lg font-semibold text-gray-900 mb-4">
              Select Voice
            </label>
            {voicesLoading ? (
              <div className="animate-pulse space-y-2">
                {[1, 2, 3].map((i) => (
                  <div key={i} className="h-12 bg-gray-200 rounded-lg"></div>
                ))}
              </div>
            ) : voices && voices.length > 0 ? (
              <div className="space-y-2 max-h-64 overflow-y-auto">
                {voices.map((voice) => (
                  <button
                    key={voice.id}
                    type="button"
                    onClick={() => setSelectedVoice(voice.id)}
                    className={`w-full p-4 rounded-lg border-2 text-left transition flex items-center justify-between ${
                      selectedVoice === voice.id
                        ? 'border-primary-500 bg-primary-50'
                        : 'border-gray-200 hover:border-gray-300'
                    }`}
                  >
                    <div>
                      <h4 className="font-medium text-gray-900">{voice.name}</h4>
                      <p className="text-sm text-gray-500">
                        {voice.language} {voice.gender && `• ${voice.gender}`}
                      </p>
                    </div>
                    <span className="text-xs text-gray-400 bg-gray-100 px-2 py-1 rounded">
                      {voice.provider}
                    </span>
                  </button>
                ))}
              </div>
            ) : (
              <p className="text-gray-500 text-center py-4">
                No voices available. Make sure the API is running and plugins are loaded.
              </p>
            )}
          </div>

          {/* Options */}
          <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
            <label className="block text-lg font-semibold text-gray-900 mb-4">
              Options
            </label>
            <div className="space-y-4">
              <label className="flex items-center gap-3">
                <input
                  type="checkbox"
                  checked={enhanceFace}
                  onChange={(e) => setEnhanceFace(e.target.checked)}
                  className="w-5 h-5 text-primary-600 rounded border-gray-300 focus:ring-primary-500"
                />
                <div>
                  <span className="font-medium text-gray-900">
                    Face Enhancement
                  </span>
                  <p className="text-sm text-gray-500">
                    Improve face quality with GFPGAN
                  </p>
                </div>
              </label>

              <label className="flex items-center gap-3">
                <input
                  type="checkbox"
                  checked={enableCaptions}
                  onChange={(e) => setEnableCaptions(e.target.checked)}
                  className="w-5 h-5 text-primary-600 rounded border-gray-300 focus:ring-primary-500"
                />
                <div>
                  <span className="font-medium text-gray-900">
                    Auto Captions
                  </span>
                  <p className="text-sm text-gray-500">
                    Generate TikTok-style captions
                  </p>
                </div>
              </label>
            </div>
          </div>

          {/* Submit */}
          <div className="flex gap-4">
            <Link
              href="/dashboard"
              className="px-6 py-3 border border-gray-300 rounded-lg font-medium text-gray-700 hover:bg-gray-50 transition"
            >
              Cancel
            </Link>
            <button
              type="submit"
              disabled={generateMutation.isPending || !script || !selectedAvatar || !selectedVoice}
              className="flex-1 bg-primary-600 text-white px-6 py-3 rounded-lg font-semibold hover:bg-primary-700 transition disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {generateMutation.isPending ? 'Generating...' : 'Generate Video'}
            </button>
          </div>

          {generateMutation.error && (
            <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-lg">
              {generateMutation.error.message}
            </div>
          )}
        </form>
      </main>
    </div>
  )
}
