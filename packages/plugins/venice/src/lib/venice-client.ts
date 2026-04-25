/**
 * Venice API Client
 * 
 * OpenAI-compatible API wrapper for Venice.ai with additional
 * Venice-specific features like web search and character support.
 */

import type { 
  VeniceModel, 
  ChatCompletionRequest, 
  ChatCompletionResponse,
  ChatCompletionStreamResponse,
  VeniceHealthStatus 
} from './types.js';

export interface VeniceClientConfig {
  apiKey: string;
  baseUrl: string;
  defaultModel?: string;
  defaultParameters?: {
    include_venice_system_prompt?: boolean;
    enable_web_search?: boolean;
    character_slug?: string;
  };
}

export class VeniceClient {
  private config: VeniceClientConfig;
  private lastRateLimitInfo: {
    limit: number;
    remaining: number;
    reset: number;
  } | null = null;

  constructor(config: VeniceClientConfig) {
    this.config = {
      defaultModel: 'llama-3.3-70b',
      defaultParameters: {},
      ...config,
    };
  }

  /**
   * Get API headers with authentication
   */
  private getHeaders(): Record<string, string> {
    return {
      'Authorization': `Bearer ${this.config.apiKey}`,
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    };
  }

  /**
   * Extract rate limit info from response headers
   */
  private updateRateLimitInfo(headers: Headers): void {
    const limit = headers.get('x-ratelimit-limit');
    const remaining = headers.get('x-ratelimit-remaining');
    const reset = headers.get('x-ratelimit-reset');

    if (limit && remaining && reset) {
      this.lastRateLimitInfo = {
        limit: parseInt(limit, 10),
        remaining: parseInt(remaining, 10),
        reset: parseInt(reset, 10),
      };
    }
  }

  /**
   * Get last known rate limit info
   */
  getRateLimitInfo(): { limit: number; remaining: number; reset: number } | null {
    return this.lastRateLimitInfo;
  }

  /**
   * List available models
   */
  async listModels(): Promise<VeniceModel[]> {
    const response = await fetch(`${this.config.baseUrl}/models`, {
      method: 'GET',
      headers: this.getHeaders(),
    });

    if (!response.ok) {
      throw new Error(`Failed to list models: ${response.status} ${response.statusText}`);
    }

    this.updateRateLimitInfo(response.headers);

    const data = await response.json();
    return data.data || [];
  }

  /**
   * Create chat completion
   */
  async createChatCompletion(
    request: Omit<ChatCompletionRequest, 'model'> & { model?: string }
  ): Promise<ChatCompletionResponse> {
    const body: ChatCompletionRequest = {
      model: request.model || this.config.defaultModel!,
      messages: request.messages,
      temperature: request.temperature,
      max_tokens: request.max_tokens,
      stream: false,
      venice_parameters: {
        ...this.config.defaultParameters,
        ...request.venice_parameters,
      },
    };

    const response = await fetch(`${this.config.baseUrl}/chat/completions`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify(body),
    });

    if (!response.ok) {
      const error = await response.text();
      throw new Error(`Chat completion failed: ${response.status} ${error}`);
    }

    this.updateRateLimitInfo(response.headers);

    return await response.json();
  }

  /**
   * Create streaming chat completion
   */
  async *createChatCompletionStream(
    request: Omit<ChatCompletionRequest, 'model' | 'stream'> & { model?: string }
  ): AsyncGenerator<ChatCompletionStreamResponse, void, unknown> {
    const body: ChatCompletionRequest = {
      model: request.model || this.config.defaultModel!,
      messages: request.messages,
      temperature: request.temperature,
      max_tokens: request.max_tokens,
      stream: true,
      venice_parameters: {
        ...this.config.defaultParameters,
        ...request.venice_parameters,
      },
    };

    const response = await fetch(`${this.config.baseUrl}/chat/completions`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify(body),
    });

    if (!response.ok) {
      const error = await response.text();
      throw new Error(`Streaming chat completion failed: ${response.status} ${error}`);
    }

    this.updateRateLimitInfo(response.headers);

    const reader = response.body?.getReader();
    if (!reader) {
      throw new Error('No response body available');
    }

    const decoder = new TextDecoder();
    let buffer = '';

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          const trimmed = line.trim();
          if (!trimmed || trimmed === 'data: [DONE]') continue;
          
          if (trimmed.startsWith('data: ')) {
            try {
              const data = JSON.parse(trimmed.slice(6));
              yield data;
            } catch (e) {
              // Skip invalid JSON
            }
          }
        }
      }
    } finally {
      reader.releaseLock();
    }
  }

  /**
   * Check API health status
   */
  async checkHealth(): Promise<VeniceHealthStatus> {
    try {
      const startTime = Date.now();
      const response = await fetch(`${this.config.baseUrl}/models`, {
        method: 'GET',
        headers: this.getHeaders(),
      });
      const latency = Date.now() - startTime;

      return {
        status: response.ok ? 'healthy' : 'degraded',
        latency,
        modelsAvailable: response.ok ? (await response.json()).data?.length || 0 : 0,
        rateLimit: this.lastRateLimitInfo || undefined,
      };
    } catch (error) {
      return {
        status: 'unhealthy',
        latency: -1,
        modelsAvailable: 0,
        error: error instanceof Error ? error.message : 'Unknown error',
      };
    }
  }
}

export { VeniceClient as default };
