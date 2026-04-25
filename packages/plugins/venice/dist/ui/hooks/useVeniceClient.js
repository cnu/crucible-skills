/**
 * useVeniceClient Hook
 *
 * React hook for Venice API client operations
 */
import { useState, useCallback, useEffect } from 'react';
export function useVeniceClient() {
    const [config, setConfig] = useState(null);
    const [isLoading, setIsLoading] = useState(false);
    const [error, setError] = useState(null);
    // Load config on mount
    useEffect(() => {
        // In a real implementation, this would call the worker's getConfig handler
        // For now, we'll just leave it null until configured
    }, []);
    const saveConfig = useCallback(async (newConfig) => {
        setIsLoading(true);
        setError(null);
        try {
            // In a real implementation, this would call the worker's saveConfig handler
            // For now, we just store it locally
            setConfig(newConfig);
        }
        catch (err) {
            setError(err instanceof Error ? err.message : 'Failed to save config');
            throw err;
        }
        finally {
            setIsLoading(false);
        }
    }, []);
    const checkHealth = useCallback(async () => {
        if (!config?.apiKey) {
            throw new Error('API key not configured');
        }
        // In a real implementation, this would call the worker's healthCheck handler
        // For now, return a mock response
        return {
            status: 'healthy',
            latencyMs: 150,
            timestamp: new Date().toISOString(),
        };
    }, [config]);
    const chatCompletion = useCallback(async (request) => {
        if (!config?.apiKey) {
            throw new Error('API key not configured');
        }
        // In a real implementation, this would call the worker's chatCompletion handler
        throw new Error('Not implemented - requires worker communication');
    }, [config]);
    const streamChatCompletion = useCallback(async function* (request) {
        if (!config?.apiKey) {
            throw new Error('API key not configured');
        }
        // In a real implementation, this would use the worker's streaming handler
        // For now, yield a mock response
        yield {
            id: 'mock',
            object: 'chat.completion.chunk',
            created: Date.now(),
            model: request.model || 'llama-3.3-70b',
            choices: [{
                    index: 0,
                    delta: { content: 'Mock streaming response. In a real implementation, this would stream actual Venice API responses.' },
                    finish_reason: null,
                }],
        };
        yield {
            id: 'mock',
            object: 'chat.completion.chunk',
            created: Date.now(),
            model: request.model || 'llama-3.3-70b',
            choices: [{
                    index: 0,
                    delta: {},
                    finish_reason: 'stop',
                }],
        };
    }, [config]);
    return {
        config,
        isLoading,
        error,
        saveConfig,
        checkHealth,
        chatCompletion,
        streamChatCompletion,
    };
}
//# sourceMappingURL=useVeniceClient.js.map