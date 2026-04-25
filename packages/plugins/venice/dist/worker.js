/**
 * Venice Plugin Worker
 *
 * Worker thread for handling Venice API operations
 */
import { createPluginWorker } from '@paperclipai/plugin-sdk';
import { VeniceClient } from './lib/venice-client.js';
const ctx = {};
// Create the plugin worker
export default createPluginWorker({
    // Initialize the worker
    async onInitialize(config) {
        ctx.config = config;
        if (!config.apiKey) {
            throw new Error('Venice API key is required');
        }
        ctx.client = new VeniceClient({
            apiKey: config.apiKey,
            baseUrl: config.baseUrl || 'https://api.venice.ai/api/v1',
            defaultModel: config.defaultModel || 'llama-3.3-70b',
            defaultParameters: config.defaultParameters || {},
        });
        // Run initial health check
        const health = await ctx.client.healthCheck();
        return {
            status: health.status,
            latencyMs: health.latencyMs,
            timestamp: health.timestamp,
        };
    },
    // Handler registry
    handlers: {
        /**
         * Health check handler
         */
        async healthCheck() {
            if (!ctx.client) {
                throw new Error('Client not initialized');
            }
            return ctx.client.healthCheck();
        },
        /**
         * List models handler
         */
        async listModels() {
            if (!ctx.client) {
                throw new Error('Client not initialized');
            }
            return ctx.client.listModels();
        },
        /**
         * Chat completion (non-streaming)
         */
        async chatCompletion(request) {
            if (!ctx.client) {
                throw new Error('Client not initialized');
            }
            return ctx.client.createChatCompletion(request);
        },
        /**
         * Save configuration
         */
        async saveConfig(config) {
            ctx.config = config;
            ctx.client = new VeniceClient({
                apiKey: config.apiKey,
                baseUrl: config.baseUrl || 'https://api.venice.ai/api/v1',
                defaultModel: config.defaultModel || 'llama-3.3-70b',
                defaultParameters: config.defaultParameters || {},
            });
            return { success: true };
        },
        /**
         * Get current configuration
         */
        async getConfig() {
            return ctx.config || null;
        },
    },
    // Streaming handlers
    streamingHandlers: {
        /**
         * Streaming chat completion
         */
        async *streamChatCompletion(request) {
            if (!ctx.client) {
                throw new Error('Client not initialized');
            }
            yield* ctx.client.streamChatCompletion(request);
        },
    },
});
//# sourceMappingURL=worker.js.map