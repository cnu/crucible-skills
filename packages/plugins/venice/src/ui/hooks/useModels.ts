/**
 * useModels Hook
 * 
 * React hook for fetching and managing Venice models
 */

import { useState, useEffect, useCallback } from 'react';
import type { ModelInfo } from '../lib/types.js';

interface UseModelsOptions {
  autoFetch?: boolean;
}

interface UseModelsResult {
  models: ModelInfo[];
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

export function useModels(
  sendMessage: (type: string, payload?: unknown) => Promise<unknown>,
  options: UseModelsOptions = {}
): UseModelsResult {
  const { autoFetch = true } = options;
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refetch = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await sendMessage('GET_MODELS') as { models: ModelInfo[] };
      setModels(response.models || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch models');
    } finally {
      setIsLoading(false);
    }
  }, [sendMessage]);

  useEffect(() => {
    if (autoFetch) {
      refetch();
    }
  }, [autoFetch, refetch]);

  return {
    models,
    isLoading,
    error,
    refetch,
  };
}
