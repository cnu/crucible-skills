/**
 * Venice Plugin Worker
 * 
 * Background worker thread for Venice.ai API operations
 */

import { defineWorker, PluginContext } from '@paperclipai/plugin-sdk';
import { VeniceClient } from './lib/venice-client.js';
import type { VeniceClientConfig } from './lib/venice-client.js';
import type { ChatMessage, ModelInfo } from './lib/types.js';

// Worker state
let veniceClient: VeniceClient | null = null;
let config: VeniceClientConfig | null = null;

interface WorkerState {
  models: ModelInfo[];
  currentConversation: ChatMessage[];
  isStreaming: boolean;
}

const state: WorkerState = {
  models: [],
  currentConversation: [],
  isStreaming: false,
};

/**
 * Initialize Venice client from stored configuration
 */
async function initClient(ctx: PluginContext): Promise<VeniceClient> {
  if (veniceClient) {
    return veniceClient;
  }

  // Load configuration from storage
  const storedConfig = await ctx.storage.get<Partial<VeniceClientConfig>>('venice_config');
  
  if (!storedConfig?.apiKey) {
    throw new Error('Venice API key not configured');
  }

  config = {
    apiKey: storedConfig.apiKey,
    baseUrl: storedConfig.baseUrl || 'https://api.venice.ai/api/v1',
    defaultModel: storedConfig.defaultModel || 'llama-3.3-70b',
    defaultParameters: storedConfig.defaultParameters || {},
  };

  veniceClient = new VeniceClient(config);
  return veniceClient;
}

export default defineWorker({
  /**
   * Worker initialization
   */
  async onInit(ctx: PluginContext) {
    console.log('[Venice Worker] Initializing...');
    
    try {
      // Try to initialize client if config exists
      const storedConfig = await ctx.storage.get<Partial<VeniceClientConfig>>('venice_config');
      if (storedConfig?.apiKey) {
        await initClient(ctx);
        
        // Pre-fetch models
        const models = await veniceClient!.listModels();
        state.models = models.map(m => ({
          id: m.id,
          name: m.id,
          description: '',
          contextWindow: m.context_window || 8192,
          capabilities: Object.entries(m.capabilities || {})
            .filter(([, v]) => v)
            .map(([k]) => k),
        }));
        
        console.log(`[Venice Worker] Loaded ${state.models.length} models`);
      }
    } catch (error) {
      console.error('[Venice Worker] Initialization error:', error);
    }
  },

  /**
   * Handle incoming messages from UI
   */
  async onMessage(ctx: PluginContext, message: unknown) {
    const msg = message as { type: string; payload: unknown };
    
    switch (msg.type) {
      case 'SET_CONFIG': {
        const newConfig = msg.payload as VeniceClientConfig;
        await ctx.storage.set('venice_config', newConfig);
        
        // Re-initialize client
        veniceClient = null;
        config = null;
        await initClient(ctx);
        
        return { success: true };
      }

      case 'GET_MODELS': {
        const client = await initClient(ctx);
        const models = await client.listModels();
        
        state.models = models.map(m => ({
          id: m.id,
          name: m.id,
          description: '',
          contextWindow: m.context_window || 8192,
          capabilities: Object.entries(m.capabilities || {})
            .filter(([, v]) => v)
            .map(([k]) => k),
        }));
        
        return { models: state.models };
      }

      case 'CHAT_COMPLETE': {
        const { messages, model, temperature, maxTokens, veniceParams } = msg.payload as {
          messages: ChatMessage[];
          model?: string;
          temperature?: number;
          maxTokens?: number;
          veniceParams?: {
            enableWebSearch?: boolean;
            characterSlug?: string;
          };
        };
        
        const client = await initClient(ctx);
        
        const response = await client.createChatCompletion({
          messages,
          model,
          temperature,
          max_tokens: maxTokens,
          venice_parameters: {
            enable_web_search: veniceParams?.enableWebSearch,
            character_slug: veniceParams?.characterSlug,
          },
        });
        
        return {
          success: true,
          response: response.choices[0]?.message?.content || '',
          usage: response.usage,
          webSearchResults: response.venice_parameters?.web_search_results,
        };
      }

      case 'CHAT_COMPLETE_STREAM': {
        const { messages, model, temperature, maxTokens, veniceParams } = msg.payload as {
          messages: ChatMessage[];
          model?: string;
          temperature?: number;
          maxTokens?: number;
          veniceParams?: {
            enableWebSearch?: boolean;
            characterSlug?: string;
          };
        };
        
        const client = await initClient(ctx);
        state.isStreaming = true;
        
        try {
          const stream = client.createChatCompletionStream({
            messages,
            model,
            temperature,
            max_tokens: maxTokens,
            venice_parameters: {
              enable_web_search: veniceParams?.enableWebSearch,
              character_slug: veniceParams?.characterSlug,
            },
          });
          
          let fullResponse = '';
          
          for await (const chunk of stream) {
            const content = chunk.choices[0]?.delta?.content || '';
            fullResponse += content;
            
            // Send progress to UI
            ctx.postMessage({
              type: 'STREAM_CHUNK',
              payload: {
                chunk: content,
                fullResponse,
              },
            });
          }
          
          return {
            success: true,
            response: fullResponse,
          };
        } finally {
          state.isStreaming = false;
        }
      }

      case 'CHECK_HEALTH': {
        try {
          const client = await initClient(ctx);
          const health = await client.checkHealth();
          return { health };
        } catch (error) {
          return {
            health: {
              status: 'unhealthy' as const,
              latency: -1,
              modelsAvailable: 0,
              error: error instanceof Error ? error.message : 'Unknown error',
            },
          };
        }
      }

      case 'GET_RATE_LIMIT': {
        if (!veniceClient) {
          return { rateLimit: null };
        }
        return { rateLimit: veniceClient.getRateLimitInfo() };
      }

      default:
        console.warn('[Venice Worker] Unknown message type:', msg.type);
        return { error: 'Unknown message type' };
    }
  },

  /**
   * Cleanup on worker stop
   */
  async onStop() {
    console.log('[Venice Worker] Stopping...');
    veniceClient = null;
    config = null;
  },
});
