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
        storage: true, // For API key storage
        fetch: true, // For API calls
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
                        type: 'string',
                        title: 'Enable Web Search',
                        enum: ['off', 'on', 'auto'],
                        default: 'off',
                    },
                    enable_web_citations: {
                        type: 'boolean',
                        title: 'Enable Web Citations',
                        default: false,
                    },
                    enable_web_scraping: {
                        type: 'boolean',
                        title: 'Enable Web Scraping',
                        default: false,
                    },
                    strip_thinking_response: {
                        type: 'boolean',
                        title: 'Strip Thinking Response',
                        default: false,
                    },
                    disable_thinking: {
                        type: 'boolean',
                        title: 'Disable Thinking',
                        default: false,
                    },
                    character_slug: {
                        type: 'string',
                        title: 'Character Slug',
                        description: 'Public Venice character ID',
                    },
                },
            },
        },
    },
    slots: [
        {
            id: 'config',
            type: 'page',
            routePath: '/config',
            title: 'Configuration',
            description: 'Configure Venice.ai API settings',
        },
        {
            id: 'models',
            type: 'page',
            routePath: '/models',
            title: 'Models',
            description: 'Browse available Venice.ai models',
        },
        {
            id: 'chat',
            type: 'page',
            routePath: '/chat',
            title: 'Chat',
            description: 'Chat with Venice.ai models',
        },
        {
            id: 'health',
            type: 'component',
            title: 'Health Status',
            description: 'Display Venice API health status',
        },
    ],
});
//# sourceMappingURL=manifest.js.map