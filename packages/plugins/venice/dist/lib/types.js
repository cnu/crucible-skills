/**
 * Venice.ai API Type Definitions
 *
 * Types for Venice.ai OpenAI-compatible API integration
 */
export class VeniceClientError extends Error {
    code;
    statusCode;
    response;
    constructor(message, code, statusCode, response) {
        super(message);
        this.code = code;
        this.statusCode = statusCode;
        this.response = response;
        this.name = 'VeniceClientError';
    }
}
export class VeniceApiKeyError extends VeniceClientError {
    constructor(message = 'Venice API key is not configured') {
        super(message, 'api_key_missing', 401);
        this.name = 'VeniceApiKeyError';
    }
}
export class VeniceNetworkError extends VeniceClientError {
    constructor(message = 'Network error connecting to Venice API') {
        super(message, 'network_error');
        this.name = 'VeniceNetworkError';
    }
}
//# sourceMappingURL=types.js.map