/**
 * useModels Hook
 *
 * React hook for fetching and managing Venice models
 */
import { useState, useCallback, useEffect } from 'react';
import { useVeniceClient } from './useVeniceClient.js';
// Mock data for development
const MOCK_MODELS = [
    {
        id: 'llama-3.3-70b',
        name: 'Llama 3.3 70B',
        description: 'Meta\'s Llama 3.3 70B model - powerful general-purpose model',
        capabilities: {
            chat_completion: true,
            vision: false,
            tools: true,
        },
        context_window: 128000,
    },
    {
        id: 'llama-3.1-405b',
        name: 'Llama 3.1 405B',
        description: 'Meta\'s largest Llama model with exceptional capabilities',
        capabilities: {
            chat_completion: true,
            vision: true,
            tools: true,
        },
        context_window: 128000,
    },
    {
        id: 'qwen-2.5-coder-32b',
        name: 'Qwen 2.5 Coder 32B',
        description: 'Specialized coding model from Alibaba',
        capabilities: {
            chat_completion: true,
            vision: false,
            tools: true,
        },
        context_window: 128000,
    },
    {
        id: 'dolphin-2.9.2-qwen2-72b',
        name: 'Dolphin 2.9.2 Qwen2 72B',
        description: 'Uncensored model based on Qwen2',
        capabilities: {
            chat_completion: true,
            vision: false,
            tools: true,
        },
        context_window: 32000,
    },
    {
        id: 'llama-3.1-8b',
        name: 'Llama 3.1 8B',
        description: 'Fast and efficient smaller model',
        capabilities: {
            chat_completion: true,
            vision: false,
            tools: false,
        },
        context_window: 128000,
    },
    {
        id: 'flux-dev',
        name: 'FLUX.1 [dev]',
        description: 'State-of-the-art image generation model',
        capabilities: {
            chat_completion: false,
            image_generation: true,
        },
    },
    {
        id: 'flux-schnell',
        name: 'FLUX.1 [schnell]',
        description: 'Fast image generation model',
        capabilities: {
            chat_completion: false,
            image_generation: true,
        },
    },
];
export function useModels() {
    const { config } = useVeniceClient();
    const [models, setModels] = useState([]);
    const [isLoading, setIsLoading] = useState(false);
    const [error, setError] = useState(null);
    const refresh = useCallback(async () => {
        if (!config?.apiKey) {
            setError('API key not configured');
            return;
        }
        setIsLoading(true);
        setError(null);
        try {
            // In a real implementation, this would call the worker's listModels handler
            // For now, use mock data
            await new Promise(resolve => setTimeout(resolve, 500)); // Simulate network delay
            setModels(MOCK_MODELS);
        }
        catch (err) {
            setError(err instanceof Error ? err.message : 'Failed to load models');
        }
        finally {
            setIsLoading(false);
        }
    }, [config]);
    // Load models on mount when config is available
    useEffect(() => {
        if (config?.apiKey && models.length === 0) {
            refresh();
        }
    }, [config, models.length, refresh]);
    return {
        models,
        isLoading,
        error,
        refresh,
    };
}
//# sourceMappingURL=useModels.js.map