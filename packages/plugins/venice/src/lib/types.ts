/**
 * Venice API Types
 * 
 * TypeScript definitions for Venice.ai API
 */

export interface VeniceModel {
  id: string;
  object: 'model';
  created: number;
  owned_by: string;
  capabilities?: {
    chat_completion?: boolean;
    embeddings?: boolean;
    image_generation?: boolean;
  };
  context_window?: number;
}

export interface ChatMessage {
  role: 'system' | 'user' | 'assistant';
  content: string;
}

export interface VeniceParameters {
  include_venice_system_prompt?: boolean;
  enable_web_search?: boolean;
  character_slug?: string;
  enable_reasoning?: boolean;
}

export interface ChatCompletionRequest {
  model: string;
  messages: ChatMessage[];
  temperature?: number;
  max_tokens?: number;
  stream?: boolean;
  venice_parameters?: VeniceParameters;
}

export interface ChatCompletionChoice {
  index: number;
  message: ChatMessage;
  finish_reason: string | null;
}

export interface ChatCompletionUsage {
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
}

export interface ChatCompletionResponse {
  id: string;
  object: 'chat.completion';
  created: number;
  model: string;
  choices: ChatCompletionChoice[];
  usage: ChatCompletionUsage;
  venice_parameters?: {
    web_search_results?: Array<{
      title: string;
      url: string;
      snippet: string;
    }>;
  };
}

export interface ChatCompletionStreamDelta {
  role?: string;
  content?: string;
}

export interface ChatCompletionStreamChoice {
  index: number;
  delta: ChatCompletionStreamDelta;
  finish_reason: string | null;
}

export interface ChatCompletionStreamResponse {
  id: string;
  object: 'chat.completion.chunk';
  created: number;
  model: string;
  choices: ChatCompletionStreamChoice[];
}

export interface VeniceHealthStatus {
  status: 'healthy' | 'degraded' | 'unhealthy';
  latency: number;
  modelsAvailable: number;
  rateLimit?: {
    limit: number;
    remaining: number;
    reset: number;
  };
  error?: string;
}

export interface ModelInfo {
  id: string;
  name: string;
  description: string;
  contextWindow: number;
  capabilities: string[];
  isFree?: boolean;
}
