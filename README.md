# UGCForge

AI-powered UGC video generation platform. Create professional talking head videos and TikTok slideshows with AI avatars.

## Features

- **Talking Head Videos**: Generate realistic talking head videos from a single image
- **Text-to-Speech**: Premium TTS with ElevenLabs (32 languages, voice cloning)
- **Lip-Sync**: SadTalker and Wav2Lip for perfect audio-visual sync
- **Face Enhancement**: GFPGAN for improved video quality
- **Plugin Architecture**: Easily add new models from HuggingFace or custom APIs
- **Hybrid Compute**: Local GPU or cloud APIs (Replicate, Modal)

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 20+
- Docker (optional, for easy setup)

### Setup

```bash
# Clone and navigate
cd ugcforge

# Run setup script
./scripts/setup.sh

# Add your API keys to .env
cp .env.example .env
# Edit .env with your keys
```

### Running with Docker

```bash
# Start all services
docker-compose up

# Or start just infrastructure (postgres, redis, minio)
docker-compose up -d postgres redis minio
```

### Running Manually

```bash
# Backend
cd backend
uvicorn app.main:app --reload

# Frontend (new terminal)
cd frontend
npm run dev
```

### Access

- Frontend: http://localhost:3000
- API: http://localhost:8000
- API Docs: http://localhost:8000/docs
- MinIO Console: http://localhost:9001

## Architecture

```
ugcforge/
├── backend/           # FastAPI application
│   ├── app/           # API endpoints and services
│   └── plugins/       # Plugin system (TTS, lip-sync, etc.)
├── frontend/          # Next.js application
├── config/            # Plugin configuration (YAML)
├── models/            # ML model weights (gitignored)
├── scripts/           # Setup and utility scripts
└── docker-compose.yml # Docker configuration
```

## Plugin System

Add new models by creating a plugin file:

```python
# backend/plugins/tts/my_provider.py
from ..base import register_plugin, ModelInfo, ModelCapability
from ..interfaces.tts import TTSProvider

@register_plugin
class MyTTSProvider(TTSProvider):
    @classmethod
    def get_info(cls) -> ModelInfo:
        return ModelInfo(
            id="my-tts",
            name="My TTS Provider",
            capabilities=[ModelCapability.TTS],
            # ...
        )

    async def generate(self, request, output_path):
        # Your implementation
        pass
```

Then enable in `config/plugins.yaml`:

```yaml
plugins:
  my-tts:
    enabled: true
    priority: 50
    settings:
      api_key: "${MY_API_KEY}"
```

## API Endpoints

- `POST /api/v1/videos/generate` - Generate UGC video
- `GET /api/v1/videos/{id}/status` - Check job status
- `GET /api/v1/avatars` - List available avatars
- `GET /api/v1/voices` - List available voices
- `GET /plugins` - List enabled plugins

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection | `postgresql+asyncpg://...` |
| `REDIS_URL` | Redis connection | `redis://localhost:6379/0` |
| `ELEVENLABS_API_KEY` | ElevenLabs TTS API key | - |
| `REPLICATE_API_TOKEN` | Replicate API token | - |
| `GPU_PROVIDER` | `local` or `cloud` | `cloud` |

## License

MIT
