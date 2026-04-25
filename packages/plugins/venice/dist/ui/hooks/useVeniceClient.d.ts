/**
 * useVeniceClient Hook
 *
 * React hook for Venice API client operations
 */
import type { VeniceConfig, HealthStatus, ChatCompletionResponse, StreamChunk, ChatCompletionRequest } from '../../lib/types.js';
interface UseVeniceClientReturn {
    config: VeniceConfig | null;
    isLoading: boolean;
    error: string | null;
    saveConfig: (config: VeniceConfig) => Promise<void>;
    checkHealth: () => Promise<HealthStatus>;
    chatCompletion: (request: Omit<ChatCompletionRequest, 'stream'>) => Promise<ChatCompletionResponse>;
    streamChatCompletion: (request: Omit<ChatCompletionRequest, 'stream'>) => AsyncGenerator<StreamChunk>;
}
export declare function useVeniceClient(): UseVeniceClientReturn;
export {};
//# sourceMappingURL=useVeniceClient.d.ts.map