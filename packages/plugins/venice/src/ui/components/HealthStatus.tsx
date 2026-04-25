/**
 * HealthStatus Component
 * 
 * Displays Venice API health and rate limit information
 */

import React, { useState, useEffect } from 'react';

interface HealthStatusProps {
  checkHealth: () => Promise<{
    status: 'healthy' | 'degraded' | 'unhealthy';
    latency: number;
    modelsAvailable: number;
    rateLimit?: {
      limit: number;
      remaining: number;
      reset: number;
    };
    error?: string;
  }>;
}

export const HealthStatus: React.FC<HealthStatusProps> = ({ checkHealth }) => {
  const [health, setHealth] = useState<{
    status: 'healthy' | 'degraded' | 'unhealthy';
    latency: number;
    modelsAvailable: number;
    rateLimit?: {
      limit: number;
      remaining: number;
      reset: number;
    };
    error?: string;
  } | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [lastChecked, setLastChecked] = useState<Date | null>(null);

  const fetchHealth = async () => {
    setIsLoading(true);
    try {
      const result = await checkHealth();
      setHealth(result);
      setLastChecked(new Date());
    } catch (error) {
      setHealth({
        status: 'unhealthy',
        latency: -1,
        modelsAvailable: 0,
        error: error instanceof Error ? error.message : 'Unknown error',
      });
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchHealth();
    
    // Auto-refresh every 60 seconds
    const interval = setInterval(fetchHealth, 60000);
    return () => clearInterval(interval);
  }, []);

  const getStatusIcon = () => {
    if (!health) return '⏳';
    switch (health.status) {
      case 'healthy': return '✅';
      case 'degraded': return '⚠️';
      case 'unhealthy': return '❌';
      default: return '❓';
    }
  };

  const getStatusClass = () => {
    if (!health) return 'unknown';
    return health.status;
  };

  return (
    <div className="health-status">
      <div className="status-header">
        <h3>Venice API Status</h3>
        <button 
          onClick={fetchHealth} 
          disabled={isLoading}
          className="refresh-button"
        >
          {isLoading ? '🔄' : '↻'} Refresh
        </button>
      </div>

      {isLoading && !health ? (
        <div className="loading">Checking health...</div>
      ) : health ? (
        <div className={`status-content ${getStatusClass()}`}>
          <div className="status-main">
            <span className="status-icon">{getStatusIcon()}</span>
            <span className="status-text">
              {health.status.charAt(0).toUpperCase() + health.status.slice(1)}
            </span>
          </div>

          {health.error && (
            <div className="error-message">
              Error: {health.error}
            </div>
          )}

          <div className="status-details">
            <div className="detail">
              <span className="label">Latency:</span>
              <span className="value">
                {health.latency >= 0 ? `${health.latency}ms` : 'N/A'}
              </span>
            </div>

            <div className="detail">
              <span className="label">Models Available:</span>
              <span className="value">{health.modelsAvailable}</span>
            </div>

            {health.rateLimit && (
              <div className="rate-limit-info">
                <div className="detail">
                  <span className="label">Rate Limit:</span>
                  <span className="value">
                    {health.rateLimit.remaining} / {health.rateLimit.limit}
                  </span>
                </div>
                <div className="rate-limit-bar">
                  <div 
                    className="rate-limit-fill"
                    style={{
                      width: `${(health.rateLimit.remaining / health.rateLimit.limit) * 100}%`,
                      backgroundColor: health.rateLimit.remaining < 10 ? '#ff4444' : '#44ff44',
                    }}
                  />
                </div>
                <small>
                  Resets at {new Date(health.rateLimit.reset * 1000).toLocaleTimeString()}
                </small>
              </div>
            )}
          </div>

          {lastChecked && (
            <div className="last-checked">
              Last checked: {lastChecked.toLocaleTimeString()}
            </div>
          )}
        </div>
      ) : null}
    </div>
  );
};

export default HealthStatus;
