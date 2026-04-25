/**
 * Venice API Client
 *
 * Client for Venice.ai OpenAI-compatible API
 */
import type { VeniceConfig, VeniceModelList, ChatCompletionRequest, ChatCompletionResponse, StreamChunk, HealthStatus, RateLimits, VeniceHeaders } from './types.js';
export declare class VeniceClient {
    private apiKey;
    private baseUrl;
    private defaultModel;
    private defaultParameters;
    constructor(config: VeniceConfig);
    /**
     * Get default headers for API requests
     */
    private getHeaders;
    /**
     * Make an API request
     */
    private request;
    /**
     * Check API health by fetching models list
     */
    healthCheck(): Promise<HealthStatus>;
    /**
     * List available models
     */
    listModels(): Promise<VeniceModelList>;
    /**
     * Create a chat completion (non-streaming)
     */
    createChatCompletion(request: Omit<ChatCompletionRequest, 'stream'>): Promise<ChatCompletionResponse>;
    /**
     * Create a streaming chat completion
     */
    streamChatCompletion(request: Omit<ChatCompletionRequest, 'stream'>): AsyncGenerator<StreamChunk>;
    /**
     * Extract rate limits and metadata from response headers
     */
    extractRateLimits(headers: Headers): RateLimits;
    /**
     * Extract Venice-specific headers
     */
    extractVeniceHeaders(headers: Headers): VeniceHeaders;
    /**
     * Parse a header value as number
     */
    private parseHeaderNumber;
}
export * from './types.js';
//# sourceMappingURL=venice-client.d.ts.map