/**
 * Venice Plugin for Paperclip
 * 
 * Venice.ai API integration for uncensored AI inference
 * with OpenAI-compatible endpoints.
 */

// Export manifest
export { default as manifest } from './manifest.js';

// Export worker
export { default as worker } from './worker.js';

// Export client and types
export { VeniceClient } from './lib/venice-client.js';
export type { VeniceClientConfig } from './lib/venice-client.js';
export type {
  VeniceModel,
  ChatMessage,
  ChatCompletionRequest,
  ChatCompletionResponse,
  ChatCompletionStreamResponse,
  VeniceHealthStatus,
  ModelInfo,
} from './lib/types.js';

// Export utilities
export {
  formatModelName,
  truncateText,
  formatRelativeTime,
  estimateTokenCount,
  debounce,
  extractCitations,
} from './lib/utils.js';

// Re-export UI components (for host integration)
export {
  ModelSelector,
  ConfigPanel,
  HealthStatus,
  ChatInterface,
  useModels,
  useVeniceClient,
} from './ui/index.js';
