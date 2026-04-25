/**
 * Utility Functions
 *
 * Helper functions for Venice plugin
 */
import type { VeniceParameters, WebCitation } from './types.js';
/**
 * Merge Venice parameters with defaults
 */
export declare function mergeVeniceParameters(defaults: VeniceParameters, override: VeniceParameters): VeniceParameters;
/**
 * Validate Venice API key format
 */
export declare function isValidApiKey(apiKey: string): boolean;
/**
 * Format model capabilities as display string
 */
export declare function formatCapabilities(capabilities: {
    chat_completion?: boolean;
    image_generation?: boolean;
    vision?: boolean;
    tools?: boolean;
    audio?: boolean;
}): string[];
/**
 * Format context window size for display
 */
export declare function formatContextWindow(tokens?: number): string;
/**
 * Parse SSE (Server-Sent Events) data
 */
export declare function parseSSEData(line: string): string | null;
/**
 * Check if SSE data indicates stream completion
 */
export declare function isStreamDone(data: string): boolean;
/**
 * Format timestamp for display
 */
export declare function formatTimestamp(timestamp: string | Date): string;
/**
 * Format latency for display
 */
export declare function formatLatency(ms: number): string;
/**
 * Format token count for display
 */
export declare function formatTokenCount(count: number): string;
/**
 * Extract web citations from response content
 * Venice returns citations in a specific format
 */
export declare function extractWebCitations(_content: string): WebCitation[];
/**
 * Default Venice API base URL
 */
export declare const DEFAULT_BASE_URL = "https://api.venice.ai/api/v1";
/**
 * Default Venice parameters
 */
export declare const DEFAULT_VENICE_PARAMETERS: VeniceParameters;
/**
 * Sort models by chat completion capability (chat-capable models first)
 */
export declare function sortModelsByChatCapability<T extends {
    capabilities: {
        chat_completion?: boolean;
    };
}>(models: T[]): T[];
/**
 * Filter models by search query
 */
export declare function filterModelsByQuery<T extends {
    id: string;
    name?: string;
    description?: string;
}>(models: T[], query: string): T[];
//# sourceMappingURL=utils.d.ts.map