# Venice.ai Paperclip Plugin

A Paperclip plugin that connects to the Venice.ai API for uncensored AI inference with OpenAI-compatible endpoints.

## Features

- **Model Discovery**: Browse and select from available Venice.ai models
- **Chat Completions**: Stream and non-streaming chat with AI models
- **Web Search**: Optional web search integration with citations
- **Character Support**: Use Venice characters for specialized responses
- **Health Monitoring**: Real-time API status and rate limit tracking
- **Privacy Focused**: No training on your conversations

## Installation

```bash
# Install dependencies
pnpm install

# Build the plugin
pnpm build

# Run typecheck
pnpm typecheck

# Run tests
pnpm test
```

## Configuration

The plugin requires a Venice.ai API key:

1. Get your API key from [venice.ai/settings/api](https://venice.ai/settings/api)
2. Configure the plugin through the Paperclip UI or set environment variables

### Configuration Options

- `apiKey` (required): Your Venice.ai API key
- `baseUrl`: API base URL (default: `https://api.venice.ai/api/v1`)
- `defaultModel`: Default model for completions (default: `llama-3.3-70b`)
- `enableWebSearch`: Enable web search by default

## Usage

### Worker API

```typescript
import { usePlugin } from '@paperclipai/plugin-sdk';

const plugin = usePlugin();

// List models
const { models } = await plugin.sendMessage('GET_MODELS');

// Chat completion
const result = await plugin.sendMessage('CHAT_COMPLETE', {
  messages: [{ role: 'user', content: 'Hello!' }],
  model: 'llama-3.3-70b',
});

// Streaming completion
await plugin.sendMessage('CHAT_COMPLETE_STREAM', {
  messages: [{ role: 'user', content: 'Tell me a story' }],
  onStreamChunk: (chunk, full) => console.log(chunk),
});
```

### React Components

```tsx
import { 
  ModelSelector, 
  ConfigPanel, 
  HealthStatus, 
  ChatInterface 
} from '@paperclipai/plugin-venice';

// Select a model
<ModelSelector 
  models={models} 
  selectedModel={selectedModel}
  onSelect={setSelectedModel}
/>

// Configure the plugin
<ConfigPanel 
  onSave={async (config) => {
    await plugin.sendMessage('SET_CONFIG', config);
  }}
/>

// Show health status
<HealthStatus checkHealth={async () => {
  const result = await plugin.sendMessage('CHECK_HEALTH');
  return result.health;
}} />

// Chat interface
<ChatInterface
  models={models}
  selectedModel={selectedModel}
  onModelChange={setSelectedModel}
  onSendMessage={async (options) => {
    return await plugin.sendMessage('CHAT_COMPLETE_STREAM', options);
  }}
  isLoading={isLoading}
/>
```

## Architecture

```
venice/
├── src/
│   ├── manifest.ts        # Plugin manifest and configuration
│   ├── worker.ts          # Background worker thread
│   ├── index.ts           # Main exports
│   ├── lib/
│   │   ├── venice-client.ts   # Venice API client
│   │   ├── types.ts           # TypeScript definitions
│   │   └── utils.ts           # Utility functions
│   └── ui/
│       ├── components/
│       │   ├── ModelSelector.tsx   # Model dropdown
│       │   ├── ConfigPanel.tsx     # Configuration UI
│       │   ├── HealthStatus.tsx    # Health monitor
│       │   └── ChatInterface.tsx   # Chat UI
│       └── hooks/
│           ├── useModels.ts      # Model fetching hook
│           └── useVeniceClient.ts # Client interaction hook
├── tests/
│   └── plugin.spec.ts     # Test suite
├── package.json
└── tsconfig.json
```

## API Endpoints

The plugin wraps the following Venice.ai API endpoints:

- `GET /models` - List available models
- `POST /chat/completions` - Create chat completion (streaming + non-streaming)

## Venice-Specific Features

### Venice Parameters

When making chat completions, you can include Venice-specific parameters:

```typescript
venice_parameters: {
  include_venice_system_prompt: false,  // Use custom system prompt
  enable_web_search: true,              // Enable web search
  character_slug: 'helpful-assistant',  // Use a character
}
```

### Web Search Results

When web search is enabled, responses include citations:

```typescript
response.venice_parameters?.web_search_results?.forEach(result => {
  console.log(`${result.title}: ${result.url}`);
});
```

## Rate Limiting

The plugin tracks rate limits from API responses:

- `X-RateLimit-Limit`: Total requests allowed
- `X-RateLimit-Remaining`: Remaining requests
- `X-RateLimit-Reset`: Unix timestamp when limit resets

## Development

```bash
# Watch mode
pnpm dev

# Type check
pnpm typecheck

# Build
pnpm build

# Test
pnpm test
```

## License

MIT

## Links

- [Venice.ai](https://venice.ai)
- [Venice API Docs](https://docs.venice.ai)
- [Paperclip Plugin SDK](https://github.com/paperclipai/plugin-sdk)
