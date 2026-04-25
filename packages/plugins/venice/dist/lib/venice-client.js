/**
 * Venice API Client
 *
 * Client for Venice.ai OpenAI-compatible API
 */
import { VeniceClientError, VeniceNetworkError } from './types.js';
export class VeniceClient {
    apiKey;
    baseUrl;
    defaultModel;
    defaultParameters;
    constructor(config) {
        this.apiKey = config.apiKey;
        this.baseUrl = config.baseUrl.replace(/\/$/, ''); // Remove trailing slash
        this.defaultModel = config.defaultModel;
        this.defaultParameters = config.defaultParameters;
    }
    /**
     * Get default headers for API requests
     */
    getHeaders() {
        return {
            'Authorization': `Bearer ${this.apiKey}`,
            'Content-Type': 'application/json',
            'Accept': 'application/json',
        };
    }
    /**
     * Make an API request
     */
    async request(endpoint, options = {}) {
        const url = `${this.baseUrl}${endpoint}`;
        try {
            const response = await fetch(url, {
                ...options,
                headers: {
                    ...this.getHeaders(),
                    ...options.headers,
                },
            });
            if (!response.ok) {
                const errorBody = await response.text();
                let errorData;
                try {
                    errorData = JSON.parse(errorBody);
                }
                catch {
                    // Not JSON, use text
                }
                throw new VeniceClientError(errorData?.error?.message || `HTTP error ${response.status}: ${errorBody}`, errorData?.error?.code, response.status, errorData);
            }
            const data = await response.json();
            return { data, headers: response.headers };
        }
        catch (error) {
            if (error instanceof VeniceClientError) {
                throw error;
            }
            if (error instanceof TypeError && error.message.includes('fetch')) {
                throw new VeniceNetworkError();
            }
            throw new VeniceClientError(error instanceof Error ? error.message : 'Unknown error');
        }
    }
    /**
     * Check API health by fetching models list
     */
    async healthCheck() {
        const startTime = Date.now();
        try {
            // Use models endpoint with limit=1 as lightweight health check
            const { headers } = await this.request('/models?limit=1');
            const latencyMs = Date.now() - startTime;
            return {
                status: 'healthy',
                latencyMs,
                version: headers.get('x-venice-version') || undefined,
                timestamp: new Date().toISOString(),
            };
        }
        catch (error) {
            const latencyMs = Date.now() - startTime;
            return {
                status: 'unhealthy',
                latencyMs,
                timestamp: new Date().toISOString(),
                error: error instanceof Error ? error.message : 'Unknown error',
            };
        }
    }
    /**
     * List available models
     */
    async listModels() {
        const { data } = await this.request('/models');
        return data;
    }
    /**
     * Create a chat completion (non-streaming)
     */
    async createChatCompletion(request) {
        // Merge with defaults
        const mergedRequest = {
            model: request.model || this.defaultModel,
            messages: request.messages,
            stream: false,
            max_tokens: request.max_tokens,
            temperature: request.temperature,
            top_p: request.top_p,
            n: request.n,
            stop: request.stop,
            presence_penalty: request.presence_penalty,
            frequency_penalty: request.frequency_penalty,
            tools: request.tools,
            tool_choice: request.tool_choice,
            user: request.user,
            venice_parameters: {
                ...this.defaultParameters,
                ...request.venice_parameters,
            },
        };
        const { data, headers } = await this.request('/chat/completions', {
            method: 'POST',
            body: JSON.stringify(mergedRequest),
        });
        // Attach Venice headers to response
        const veniceHeaders = this.extractVeniceHeaders(headers);
        return {
            ...data,
            venice_headers: veniceHeaders,
        };
    }
    /**
     * Create a streaming chat completion
     */
    async *streamChatCompletion(request) {
        // Merge with defaults
        const mergedRequest = {
            model: request.model || this.defaultModel,
            messages: request.messages,
            stream: true,
            max_tokens: request.max_tokens,
            temperature: request.temperature,
            top_p: request.top_p,
            n: request.n,
            stop: request.stop,
            presence_penalty: request.presence_penalty,
            frequency_penalty: request.frequency_penalty,
            tools: request.tools,
            tool_choice: request.tool_choice,
            user: request.user,
            venice_parameters: {
                ...this.defaultParameters,
                ...request.venice_parameters,
            },
        };
        const url = `${this.baseUrl}/chat/completions`;
        try {
            const response = await fetch(url, {
                method: 'POST',
                headers: this.getHeaders(),
                body: JSON.stringify(mergedRequest),
            });
            if (!response.ok) {
                const errorBody = await response.text();
                let errorData;
                try {
                    errorData = JSON.parse(errorBody);
                }
                catch {
                    // Not JSON
                }
                throw new VeniceClientError(errorData?.error?.message || `HTTP error ${response.status}`, errorData?.error?.code, response.status, errorData);
            }
            if (!response.body) {
                throw new VeniceClientError('Response body is null');
            }
            // Parse SSE stream
            const reader = response.body.getReader();
            const decoder = new TextDecoder();
            let buffer = '';
            try {
                while (true) {
                    const { done, value } = await reader.read();
                    if (done) {
                        break;
                    }
                    buffer += decoder.decode(value, { stream: true });
                    // Process complete SSE events
                    const lines = buffer.split('\n');
                    buffer = lines.pop() || ''; // Keep incomplete line in buffer
                    for (const line of lines) {
                        if (line.startsWith('data: ')) {
                            const data = line.slice(6);
                            if (data === '[DONE]') {
                                return;
                            }
                            try {
                                const chunk = JSON.parse(data);
                                yield chunk;
                            }
                            catch (error) {
                                // Skip malformed chunks
                                console.warn('Failed to parse SSE chunk:', error);
                            }
                        }
                    }
                }
            }
            finally {
                reader.releaseLock();
            }
        }
        catch (error) {
            if (error instanceof VeniceClientError) {
                throw error;
            }
            if (error instanceof TypeError && error.message.includes('fetch')) {
                throw new VeniceNetworkError();
            }
            throw new VeniceClientError(error instanceof Error ? error.message : 'Unknown error');
        }
    }
    /**
     * Extract rate limits and metadata from response headers
     */
    extractRateLimits(headers) {
        return {
            remainingRequests: this.parseHeaderNumber(headers.get('x-ratelimit-remaining-requests')),
            remainingTokens: this.parseHeaderNumber(headers.get('x-ratelimit-remaining-tokens')),
            balanceUsd: this.parseHeaderNumber(headers.get('x-venice-balance-usd')),
            modelId: headers.get('x-venice-model-id'),
            requestId: headers.get('cf-ray') || headers.get('x-request-id'),
        };
    }
    /**
     * Extract Venice-specific headers
     */
    extractVeniceHeaders(headers) {
        return {
            'x-venice-balance-usd': headers.get('x-venice-balance-usd') || undefined,
            'x-ratelimit-remaining-requests': headers.get('x-ratelimit-remaining-requests') || undefined,
            'x-ratelimit-remaining-tokens': headers.get('x-ratelimit-remaining-tokens') || undefined,
            'x-venice-model-id': headers.get('x-venice-model-id') || undefined,
            'cf-ray': headers.get('cf-ray') || undefined,
            'x-request-id': headers.get('x-request-id') || undefined,
        };
    }
    /**
     * Parse a header value as number
     */
    parseHeaderNumber(value) {
        if (!value)
            return null;
        const parsed = parseFloat(value);
        return isNaN(parsed) ? null : parsed;
    }
}
// Re-export types
export * from './types.js';
//# sourceMappingURL=venice-client.js.map