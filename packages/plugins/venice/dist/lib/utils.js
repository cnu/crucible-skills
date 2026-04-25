/**
 * Utility Functions
 *
 * Helper functions for Venice plugin
 */
/**
 * Merge Venice parameters with defaults
 */
export function mergeVeniceParameters(defaults, override) {
    return {
        ...defaults,
        ...override,
    };
}
/**
 * Validate Venice API key format
 */
export function isValidApiKey(apiKey) {
    // Venice API keys are typically UUID-like or have a specific format
    // This is a basic check - API keys should be non-empty and reasonable length
    if (!apiKey || typeof apiKey !== 'string')
        return false;
    return apiKey.length >= 20;
}
/**
 * Format model capabilities as display string
 */
export function formatCapabilities(capabilities) {
    const caps = [];
    if (capabilities.chat_completion)
        caps.push('Chat');
    if (capabilities.image_generation)
        caps.push('Image');
    if (capabilities.vision)
        caps.push('Vision');
    if (capabilities.tools)
        caps.push('Tools');
    if (capabilities.audio)
        caps.push('Audio');
    return caps;
}
/**
 * Format context window size for display
 */
export function formatContextWindow(tokens) {
    if (!tokens)
        return 'Unknown';
    if (tokens >= 1000000) {
        return `${(tokens / 1000000).toFixed(1)}M`;
    }
    else if (tokens >= 1000) {
        return `${(tokens / 1000).toFixed(0)}K`;
    }
    return tokens.toString();
}
/**
 * Parse SSE (Server-Sent Events) data
 */
export function parseSSEData(line) {
    if (!line.startsWith('data: '))
        return null;
    return line.slice(6);
}
/**
 * Check if SSE data indicates stream completion
 */
export function isStreamDone(data) {
    return data === '[DONE]';
}
/**
 * Format timestamp for display
 */
export function formatTimestamp(timestamp) {
    const date = typeof timestamp === 'string' ? new Date(timestamp) : timestamp;
    return date.toLocaleString();
}
/**
 * Format latency for display
 */
export function formatLatency(ms) {
    if (ms < 1000) {
        return `${ms.toFixed(0)}ms`;
    }
    return `${(ms / 1000).toFixed(2)}s`;
}
/**
 * Format token count for display
 */
export function formatTokenCount(count) {
    if (count >= 1000000) {
        return `${(count / 1000000).toFixed(1)}M`;
    }
    else if (count >= 1000) {
        return `${(count / 1000).toFixed(1)}K`;
    }
    return count.toString();
}
/**
 * Extract web citations from response content
 * Venice returns citations in a specific format
 */
export function extractWebCitations(_content) {
    // Venice citations are typically formatted as [1], [2], etc. in the content
    // with actual URLs provided separately in the response
    const citations = [];
    // This is a placeholder - actual implementation would parse Venice's citation format
    // Venice typically includes citations in the response metadata
    // _content parameter reserved for future implementation
    return citations;
}
/**
 * Default Venice API base URL
 */
export const DEFAULT_BASE_URL = 'https://api.venice.ai/api/v1';
/**
 * Default Venice parameters
 */
export const DEFAULT_VENICE_PARAMETERS = {
    include_venice_system_prompt: false,
    enable_web_search: 'off',
    enable_web_citations: false,
    enable_web_scraping: false,
    strip_thinking_response: false,
    disable_thinking: false,
};
/**
 * Sort models by chat completion capability (chat-capable models first)
 */
export function sortModelsByChatCapability(models) {
    return [...models].sort((a, b) => {
        const aChat = a.capabilities.chat_completion ? 1 : 0;
        const bChat = b.capabilities.chat_completion ? 1 : 0;
        return bChat - aChat;
    });
}
/**
 * Filter models by search query
 */
export function filterModelsByQuery(models, query) {
    if (!query.trim())
        return models;
    const lowerQuery = query.toLowerCase();
    return models.filter(model => {
        const searchable = [
            model.id,
            model.name || '',
            model.description || '',
        ].join(' ').toLowerCase();
        return searchable.includes(lowerQuery);
    });
}
//# sourceMappingURL=utils.js.map