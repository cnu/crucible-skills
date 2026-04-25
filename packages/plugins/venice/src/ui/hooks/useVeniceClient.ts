/**
 * useVeniceClient Hook
 * 
 * React hook for interacting with the Venice worker
 */

import { useState, useCallback, useRef } from 'react';
import type { ChatMessage } from '../../lib/types.js';

interface ChatCompletionOptions {
  messages: ChatMessage[];
  model?: string;
  temperature?: number;
  maxTokens?: number;
  veniceParams?: {
    enableWebSearch?: boolean;
    characterSlug?: string;
  };
  onStreamChunk?: (chunk: string, fullResponse: string) => void;
}

interface ChatCompletionResult {
  response: string;
  usage?: {
    prompt_tokens: number;
    completion_tokens: number;
    total_tokens: number;
  };
  webSearchResults?: Array<{
    title: string;
    url: string;
    snippet: string;
  }>;
}

interface UseVeniceClientResult {
  isLoading: boolean;
  isStreaming: boolean;
  error: string | null;
  sendMessage: (type: string, payload?: unknown) => Promise<unknown>;
  chatComplete: (options: ChatCompletionOptions) => Promise<ChatCompletionResult | null>;
  checkHealth: () => Promise<{ status: string; latency: number; modelsAvailable: number }>;
}

export function useVeniceClient(
  workerRef: { current: { sendMessage: (type: string, payload?: unknown) => Promise<unknown> } | null }
): UseVeniceClientResult {
  const [isLoading, setIsLoading] = useState(false);
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const sendMessage = useCallback(
    async (type: string, payload?: unknown): Promise<unknown> => {
      if (!workerRef.current) {
        throw new Error('Worker not initialized');
      }
      return workerRef.current.sendMessage(type, payload);
    },
    [workerRef]
  );

  const chatComplete = useCallback(
    async (options: ChatCompletionOptions): Promise<ChatCompletionResult | null> => {
      setIsLoading(true);
      setError(null);

      try {
        if (options.onStreamChunk) {
          // Streaming mode
          setIsStreaming(true);
          
          const response = await sendMessage('CHAT_COMPLETE_STREAM', {
            messages: options.messages,
            model: options.model,
            temperature: options.temperature,
            maxTokens: options.maxTokens,
            veniceParams: options.veniceParams,
          }) as ChatCompletionResult;
          
          return response;
        } else {
          // Non-streaming mode
          const response = await sendMessage('CHAT_COMPLETE', {
            messages: options.messages,
            model: options.model,
            temperature: options.temperature,
            maxTokens: options.maxTokens,
            veniceParams: options.veniceParams,
          }) as ChatCompletionResult;
          
          return response;
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Chat completion failed');
        return null;
      } finally {
        setIsLoading(false);
        setIsStreaming(false);
      }
    },
    [sendMessage]
  );

  const checkHealth = useCallback(async () => {
    try {
      const response = await sendMessage('CHECK_HEALTH') as {
        health: { status: string; latency: number; modelsAvailable: number };
      };
      return response.health;
    } catch (err) {
      return {
        status: 'unhealthy',
        latency: -1,
        modelsAvailable: 0,
      };
    }
  }, [sendMessage]);

  return {
    isLoading,
    isStreaming,
    error,
    sendMessage,
    chatComplete,
    checkHealth,
  };
}
