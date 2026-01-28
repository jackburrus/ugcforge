/**
 * API Client for UGCForge Backend
 */

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export interface Voice {
  id: string;
  name: string;
  language: string;
  gender?: string;
  accent?: string;
  preview_url?: string;
  provider: string;
}

export interface Avatar {
  id: string;
  name: string;
  description?: string;
  thumbnail_url?: string;
  source_type: string;
  gender?: string;
  age_range?: string;
}

export interface VideoGenerateRequest {
  script: string;
  avatar_id: string;
  voice_id: string;
  enhance_face?: boolean;
  enable_captions?: boolean;
  caption_style?: string;
  tts_plugin?: string;
  lipsync_plugin?: string;
  enhance_plugin?: string;
}

export interface VideoGenerateResponse {
  job_id: string;
  status: string;
  message: string;
}

export interface VideoStatus {
  job_id: string;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  progress: number;
  current_step?: string;
  video_url?: string;
  error?: string;
}

export interface Plugin {
  id: string;
  name: string;
  version: string;
  capabilities: string[];
  description: string;
  source: string;
  quality_score: number;
  speed_score: number;
}

class ApiClient {
  private baseUrl: string;

  constructor(baseUrl: string = API_BASE) {
    this.baseUrl = baseUrl;
  }

  private async fetch<T>(
    endpoint: string,
    options: RequestInit = {}
  ): Promise<T> {
    const response = await fetch(`${this.baseUrl}${endpoint}`, {
      ...options,
      headers: {
        'Content-Type': 'application/json',
        ...options.headers,
      },
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(error.detail || `API error: ${response.status}`);
    }

    return response.json();
  }

  // Health
  async health(): Promise<{ status: string; app: string; version: string }> {
    return this.fetch('/health');
  }

  // Plugins
  async listPlugins(): Promise<{ plugins: Plugin[] }> {
    return this.fetch('/plugins');
  }

  // Voices
  async listVoices(language?: string): Promise<Voice[]> {
    const params = language ? `?language=${language}` : '';
    return this.fetch(`/api/v1/voices${params}`);
  }

  async getVoice(voiceId: string): Promise<Voice> {
    return this.fetch(`/api/v1/voices/${voiceId}`);
  }

  // Avatars
  async listAvatars(filters?: {
    gender?: string;
    age_range?: string;
  }): Promise<Avatar[]> {
    const params = new URLSearchParams();
    if (filters?.gender) params.set('gender', filters.gender);
    if (filters?.age_range) params.set('age_range', filters.age_range);
    const query = params.toString() ? `?${params}` : '';
    return this.fetch(`/api/v1/avatars${query}`);
  }

  async getAvatar(avatarId: string): Promise<Avatar> {
    return this.fetch(`/api/v1/avatars/${avatarId}`);
  }

  // Videos
  async generateVideo(
    request: VideoGenerateRequest
  ): Promise<VideoGenerateResponse> {
    return this.fetch('/api/v1/videos/generate', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  async getVideoStatus(jobId: string): Promise<VideoStatus> {
    return this.fetch(`/api/v1/videos/${jobId}/status`);
  }

  async getVideo(jobId: string): Promise<{ video_url: string }> {
    return this.fetch(`/api/v1/videos/${jobId}`);
  }
}

export const api = new ApiClient();
export default api;
