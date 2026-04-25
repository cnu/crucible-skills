import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
/**
 * HealthStatus Component
 *
 * Display Venice API health status
 */
import React, { useState, useEffect, useCallback } from 'react';
import { useVeniceClient } from '../hooks/useVeniceClient.js';
export function HealthStatus() {
    const { checkHealth, config } = useVeniceClient();
    const [health, setHealth] = useState(null);
    const [isLoading, setIsLoading] = useState(false);
    const [error, setError] = useState(null);
    const refreshHealth = useCallback(async () => {
        if (!config?.apiKey) {
            setError('API key not configured');
            return;
        }
        setIsLoading(true);
        setError(null);
        try {
            const status = await checkHealth();
            setHealth(status);
        }
        catch (err) {
            setError(err instanceof Error ? err.message : 'Health check failed');
            setHealth(null);
        }
        finally {
            setIsLoading(false);
        }
    }, [checkHealth, config]);
    // Auto-refresh every 30 seconds
    useEffect(() => {
        refreshHealth();
        const interval = setInterval(refreshHealth, 30000);
        return () => clearInterval(interval);
    }, [refreshHealth]);
    const getStatusColor = () => {
        if (!health)
            return '#999';
        switch (health.status) {
            case 'healthy': return '#28a745';
            case 'unhealthy': return '#dc3545';
            default: return '#ffc107';
        }
    };
    const formatLatency = (ms) => {
        if (ms < 1000)
            return `${ms}ms`;
        return `${(ms / 1000).toFixed(2)}s`;
    };
    return (_jsxs("div", { style: { padding: '15px', border: '1px solid #ddd', borderRadius: '8px' }, children: [_jsxs("div", { style: { display: 'flex', alignItems: 'center', marginBottom: '10px' }, children: [_jsx("div", { style: {
                            width: '12px',
                            height: '12px',
                            borderRadius: '50%',
                            background: getStatusColor(),
                            marginRight: '10px',
                            animation: isLoading ? 'pulse 1s infinite' : undefined,
                        } }), _jsxs("span", { style: { fontWeight: 'bold' }, children: ["Venice API Status: ", health?.status || 'Unknown'] })] }), health && (_jsxs("div", { style: { fontSize: '14px', color: '#666' }, children: [_jsxs("div", { children: ["Latency: ", formatLatency(health.latencyMs)] }), health.version && _jsxs("div", { children: ["Version: ", health.version] }), _jsxs("div", { children: ["Last check: ", new Date(health.timestamp).toLocaleTimeString()] })] })), error && (_jsxs("div", { style: { color: '#dc3545', fontSize: '14px', marginTop: '10px' }, children: ["Error: ", error] })), _jsx("button", { onClick: refreshHealth, disabled: isLoading, style: {
                    marginTop: '10px',
                    padding: '5px 15px',
                    fontSize: '14px',
                    background: '#f8f9fa',
                    border: '1px solid #ddd',
                    borderRadius: '4px',
                    cursor: isLoading ? 'not-allowed' : 'pointer',
                }, children: isLoading ? 'Checking...' : 'Refresh' }), _jsx("style", { children: `
        @keyframes pulse {
          0%, 100% { opacity: 1; }
          50% { opacity: 0.5; }
        }
      ` })] }));
}
//# sourceMappingURL=HealthStatus.js.map