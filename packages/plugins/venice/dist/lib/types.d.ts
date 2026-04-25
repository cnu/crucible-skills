/**
 * Venice.ai API Type Definitions
 *
 * Types for Venice.ai OpenAI-compatible API integration
 */
export interface VeniceConfig {
    /** Venice.ai API key */
    apiKey: string;
    /** Base URL for Venice API (default: https://api.venice.ai/api/v1) */
    baseUrl: string;
    /** Default model ID for completions */
    defaultModel: string;
    /** Default parameters for all requests */
    defaultParameters: VeniceParameters;
}
export interface VeniceParameters {
    /** Include Venice default system prompts */
    include_venice_system_prompt?: boolean;
    /** Enable web search (off/on/auto) */
    enable_web_search?: 'off' | 'on' | 'auto';
    /** Request citations in response */
    enable_web_citations?: boolean;
    /** Enable URL scraping */
    enable_web_scraping?: boolean;
    /** Strip thinking blocks from response */
    strip_thinking_response?: boolean;
    /** Disable reasoning on supported models */
    disable_thinking?: boolean;
    /** Public Venice character ID */
    character_slug?: string;
}
export interface VeniceModel {
    /** Model identifier */
    id: string;
    /** Model name */
    name: string;
    /** Model description */
    description?: string;
    /** Model capabilities */
    capabilities: ModelCapabilities;
    /** Context window size in tokens */
    context_window?: number;
    /** Maximum tokens per request */
    max_tokens?: number;
    /** Pricing information */
    pricing?: ModelPricing;
}
export interface ModelCapabilities {
    /** Supports chat completions */
    chat_completion: boolean;
    /** Supports image generation */
    image_generation?: boolean;
    /** Supports vision (image input) */
    vision?: boolean;
    /** Supports tool calling */
    tools?: boolean;
    /** Supports audio */
    audio?: boolean;
}
export interface ModelPricing {
    /** Price per input token */
    input_price_per_token: number;
    /** Price per output token */
    output_price_per_token: number;
}
export interface VeniceModelList {
    /** Available models */
    data: VeniceModel[];
    /** Object type */
    object: 'list';
}
export type ChatRole = 'system' | 'user' | 'assistant' | 'tool';
export interface ChatMessage {
    /** Message role */
    role: ChatRole;
    /** Message content (string or array of content parts) */
    content: string | ChatContent[];
    /** Tool calls (for assistant messages) */
    tool_calls?: ToolCall[];
    /** Tool call ID (for tool messages) */
    tool_call_id?: string;
    /** Message name (for tool messages) */
    name?: string;
}
export type ChatContent = TextContent | ImageContent;
export interface TextContent {
    type: 'text';
    text: string;
}
export interface ImageContent {
    type: 'image_url';
    image_url: {
        url: string;
        detail?: 'low' | 'high' | 'auto';
    };
}
export interface ToolCall {
    /** Tool call ID */
    id: string;
    /** Tool type */
    type: 'function';
    /** Function call details */
    function: {
        /** Function name */
        name: string;
        /** Function arguments as JSON string */
        arguments: string;
    };
}
export interface ToolDefinition {
    /** Tool type */
    type: 'function';
    /** Function definition */
    function: {
        /** Function name */
        name: string;
        /** Function description */
        description?: string;
        /** JSON schema for parameters */
        parameters: Record<string, unknown>;
    };
}
export interface ChatCompletionRequest {
    /** Model ID */
    model: string;
    /** Messages for the conversation */
    messages: ChatMessage[];
    /** Whether to stream the response */
    stream?: boolean;
    /** Maximum tokens to generate */
    max_tokens?: number;
    /** Temperature (0-2) */
    temperature?: number;
    /** Top-p sampling */
    top_p?: number;
    /** Number of completions to generate */
    n?: number;
    /** Stop sequences */
    stop?: string | string[];
    /** Presence penalty */
    presence_penalty?: number;
    /** Frequency penalty */
    frequency_penalty?: number;
    /** Tool definitions */
    tools?: ToolDefinition[];
    /** Tool choice */
    tool_choice?: 'auto' | 'none' | ToolChoice;
    /** Venice-specific parameters */
    venice_parameters?: VeniceParameters;
    /** User identifier */
    user?: string;
}
export interface ToolChoice {
    type: 'function';
    function: {
        name: string;
    };
}
export interface ChatCompletionResponse {
    /** Response ID */
    id: string;
    /** Object type */
    object: 'chat.completion';
    /** Creation timestamp */
    created: number;
    /** Model used */
    model: string;
    /** Completion choices */
    choices: CompletionChoice[];
    /** Token usage statistics */
    usage?: TokenUsage;
    /** System fingerprint */
    system_fingerprint?: string;
    /** Venice-specific response headers data */
    venice_headers?: VeniceHeaders;
}
export interface CompletionChoice {
    /** Choice index */
    index: number;
    /** Generated message */
    message: ChatMessage;
    /** Finish reason */
    finish_reason: 'stop' | 'length' | 'tool_calls' | 'content_filter' | null;
    /** Log probabilities (if requested) */
    logprobs?: LogProbs | null;
}
export interface TokenUsage {
    /** Prompt tokens */
    prompt_tokens: number;
    /** Completion tokens */
    completion_tokens: number;
    /** Total tokens */
    total_tokens: number;
}
export interface LogProbs {
    /** Token log probabilities */
    content: LogProbItem[] | null;
}
export interface LogProbItem {
    /** Token */
    token: string;
    /** Log probability */
    logprob: number;
    /** Byte representation */
    bytes: number[] | null;
    /** Top alternative tokens */
    top_logprobs: TopLogProb[];
}
export interface TopLogProb {
    /** Token */
    token: string;
    /** Log probability */
    logprob: number;
    /** Byte representation */
    bytes: number[] | null;
}
export interface StreamChunk {
    /** Chunk ID */
    id: string;
    /** Object type */
    object: 'chat.completion.chunk';
    /** Creation timestamp */
    created: number;
    /** Model used */
    model: string;
    /** Stream choices */
    choices: StreamChoice[];
    /** System fingerprint */
    system_fingerprint?: string;
}
export interface StreamChoice {
    /** Choice index */
    index: number;
    /** Delta content */
    delta: StreamDelta;
    /** Finish reason (null while streaming) */
    finish_reason: 'stop' | 'length' | 'tool_calls' | 'content_filter' | null;
    /** Log probabilities */
    logprobs?: LogProbs | null;
}
export interface StreamDelta {
    /** Role (only in first chunk) */
    role?: ChatRole;
    /** Content delta */
    content?: string;
    /** Tool calls delta */
    tool_calls?: ToolCallDelta[];
}
export interface ToolCallDelta {
    /** Tool call index */
    index: number;
    /** Tool call ID (first chunk) */
    id?: string;
    /** Tool type */
    type?: 'function';
    /** Function delta */
    function?: {
        /** Function name (first chunk) */
        name?: string;
        /** Arguments delta (streaming JSON) */
        arguments?: string;
    };
}
export interface VeniceHeaders {
    /** Account balance in USD */
    'x-venice-balance-usd'?: string;
    /** Rate limit remaining requests */
    'x-ratelimit-remaining-requests'?: string;
    /** Rate limit remaining tokens */
    'x-ratelimit-remaining-tokens'?: string;
    /** Model ID used for the request */
    'x-venice-model-id'?: string;
    /** Request ID for debugging */
    'cf-ray'?: string;
    /** Request ID */
    'x-request-id'?: string;
}
export interface RateLimits {
    /** Remaining requests */
    remainingRequests: number | null;
    /** Remaining tokens */
    remainingTokens: number | null;
    /** Account balance */
    balanceUsd: number | null;
    /** Model ID */
    modelId: string | null;
    /** Request ID */
    requestId: string | null;
}
export interface HealthStatus {
    /** API status */
    status: 'healthy' | 'unhealthy' | 'unknown';
    /** Response latency in milliseconds */
    latencyMs: number;
    /** API version or info */
    version?: string;
    /** Timestamp of health check */
    timestamp: string;
    /** Error message if unhealthy */
    error?: string;
}
export interface WebCitation {
    /** Citation index */
    index: number;
    /** URL source */
    url: string;
    /** Title of the source */
    title?: string;
    /** Snippet or excerpt */
    snippet?: string;
}
export interface WebSearchResult {
    /** Search query used */
    query?: string;
    /** Citations found */
    citations: WebCitation[];
}
export interface VeniceApiError {
    /** Error object */
    error: {
        /** Error message */
        message: string;
        /** Error type */
        type: string;
        /** Error code */
        code?: string;
        /** Parameter that caused error */
        param?: string;
    };
}
export declare class VeniceClientError extends Error {
    readonly code?: string | undefined;
    readonly statusCode?: number | undefined;
    readonly response?: unknown | undefined;
    constructor(message: string, code?: string | undefined, statusCode?: number | undefined, response?: unknown | undefined);
}
export declare class VeniceApiKeyError extends VeniceClientError {
    constructor(message?: string);
}
export declare class VeniceNetworkError extends VeniceClientError {
    constructor(message?: string);
}
//# sourceMappingURL=types.d.ts.map