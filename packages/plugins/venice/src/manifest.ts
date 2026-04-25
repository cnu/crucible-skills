/**
 * Venice Plugin Manifest
 * 
 * Plugin configuration and capabilities
 */

import { defineManifest } from '@paperclipai/plugin-sdk';

export default defineManifest({
  name: '@paperclipai/plugin-venice',
  version: '0.1.0',
  description: 'Venice.ai API integration for uncensored AI inference',
  
  capabilities: {
    storage: true,  // For API key storage
    fetch: true,    // For API calls
    ui: {
      pages: true,
      components: true,
    },
  },
  
  configuration: {
    schema: {
      apiKey: {
        type: 'string',
        title: 'API Key',
        description: 'Your Venice.ai API key',
        format: 'password',
        required: true,
      },
      baseUrl: {
        type: 'string',
        title: 'Base URL',
        description: 'Venice API base URL',
        default: 'https://api.venice.ai/api/v1',
      },
      defaultModel: {
        type: 'string',
        title: 'Default Model',
        description: 'Default model for chat completions',
        default: 'llama-3.3-70b',
      },
      defaultParameters: {
        type: 'object',
        title: 'Default Parameters',
        description: 'Default Venice-specific parameters',
        properties: {
          include_venice_system_prompt: {
            type: 'boolean',
            title: 'Include Venice System Prompt',
            default: false,
          },
          enable_web_search: {
            type: 'boolean',
            title: 'Enable Web Search',
            default: false,
          },
          character_slug: {
            type: 'string',
            title: 'Character Slug',
            description: 'Character to use for responses',
            default: '',
          },
        },
      },
    },
  },
  
  slots: [
    {
      name: 'chat',
      type: 'page',
      title: 'Venice Chat',
      description: 'Chat interface for Venice.ai models',
      routePath: '/venice/chat',
    },
    {
      name: 'model-selector',
      type: 'component',
      title: 'Model Selector',
      description: 'Select Venice.ai models',
    },
    {
      name: 'config',
      type: 'page',
      title: 'Configuration',
      description: 'Plugin configuration',
      routePath: '/venice/config',
    },
  ],
  
  worker: {
    entry: './worker.js',
  },
});
