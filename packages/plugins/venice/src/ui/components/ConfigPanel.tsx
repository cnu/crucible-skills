/**
 * ConfigPanel Component
 * 
 * Configuration UI for Venice API key and settings
 */

import React, { useState, useEffect } from 'react';

interface ConfigPanelProps {
  initialConfig?: {
    apiKey?: string;
    baseUrl?: string;
    defaultModel?: string;
    enableWebSearch?: boolean;
  };
  onSave: (config: {
    apiKey: string;
    baseUrl: string;
    defaultModel: string;
    defaultParameters: {
      enable_web_search: boolean;
    };
  }) => void;
}

export const ConfigPanel: React.FC<ConfigPanelProps> = ({
  initialConfig = {},
  onSave,
}) => {
  const [apiKey, setApiKey] = useState(initialConfig.apiKey || '');
  const [baseUrl, setBaseUrl] = useState(initialConfig.baseUrl || 'https://api.venice.ai/api/v1');
  const [defaultModel, setDefaultModel] = useState(initialConfig.defaultModel || 'llama-3.3-70b');
  const [enableWebSearch, setEnableWebSearch] = useState(initialConfig.enableWebSearch || false);
  const [isSaving, setIsSaving] = useState(false);
  const [saveStatus, setSaveStatus] = useState<'idle' | 'success' | 'error'>('idle');

  useEffect(() => {
    setApiKey(initialConfig.apiKey || '');
    setBaseUrl(initialConfig.baseUrl || 'https://api.venice.ai/api/v1');
    setDefaultModel(initialConfig.defaultModel || 'llama-3.3-70b');
    setEnableWebSearch(initialConfig.enableWebSearch || false);
  }, [initialConfig]);

  const handleSave = async () => {
    if (!apiKey.trim()) {
      setSaveStatus('error');
      return;
    }

    setIsSaving(true);
    setSaveStatus('idle');

    try {
      await onSave({
        apiKey: apiKey.trim(),
        baseUrl: baseUrl.trim() || 'https://api.venice.ai/api/v1',
        defaultModel: defaultModel.trim() || 'llama-3.3-70b',
        defaultParameters: {
          enable_web_search: enableWebSearch,
        },
      });
      setSaveStatus('success');
    } catch (error) {
      setSaveStatus('error');
    } finally {
      setIsSaving(false);
    }
  };

  const isConfigured = apiKey.trim().length > 0;

  return (
    <div className="venice-config-panel">
      <h2>Venice.ai Configuration</h2>
      
      <div className="config-section">
        <div className={`config-status ${isConfigured ? 'configured' : 'not-configured'}`}>
          {isConfigured ? '✓ Configured' : '⚠ API key required'}
        </div>
      </div>

      <div className="config-form">
        <div className="form-group">
          <label htmlFor="api-key">API Key *</label>
          <input
            id="api-key"
            type="password"
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            placeholder="venice_..."
          />
          <small>
            Get your API key from{' '}
            <a href="https://venice.ai/settings/api" target="_blank" rel="noopener noreferrer">
              venice.ai/settings/api
            </a>
          </small>
        </div>

        <div className="form-group">
          <label htmlFor="base-url">Base URL</label>
          <input
            id="base-url"
            type="text"
            value={baseUrl}
            onChange={(e) => setBaseUrl(e.target.value)}
            placeholder="https://api.venice.ai/api/v1"
          />
        </div>

        <div className="form-group">
          <label htmlFor="default-model">Default Model</label>
          <input
            id="default-model"
            type="text"
            value={defaultModel}
            onChange={(e) => setDefaultModel(e.target.value)}
            placeholder="llama-3.3-70b"
          />
        </div>

        <div className="form-group checkbox">
          <label>
            <input
              type="checkbox"
              checked={enableWebSearch}
              onChange={(e) => setEnableWebSearch(e.target.checked)}
            />
            Enable Web Search by default
          </label>
        </div>

        <div className="form-actions">
          <button
            onClick={handleSave}
            disabled={isSaving || !apiKey.trim()}
            className="save-button"
          >
            {isSaving ? 'Saving...' : 'Save Configuration'}
          </button>
        </div>

        {saveStatus === 'success' && (
          <div className="status-message success">
            ✓ Configuration saved successfully!
          </div>
        )}

        {saveStatus === 'error' && (
          <div className="status-message error">
            ✗ Failed to save. Please check your API key.
          </div>
        )}
      </div>

      <div className="config-info">
        <h3>About Venice.ai</h3>
        <p>
          Venice.ai provides uncensored AI inference with OpenAI-compatible APIs.
          All your API calls are processed directly through Venice's infrastructure.
        </p>
        <ul>
          <li>Privacy-focused: no training on your data</li>
          <li>Multiple open-source models available</li>
          <li>Optional web search integration</li>
          <li>Character/role support</li>
        </ul>
      </div>
    </div>
  );
};

export default ConfigPanel;
