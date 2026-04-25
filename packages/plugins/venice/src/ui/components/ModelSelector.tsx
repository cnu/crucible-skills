/**
 * ModelSelector Component
 * 
 * Dropdown for selecting Venice.ai models
 */

import React from 'react';
import type { ModelInfo } from '../../lib/types.js';

interface ModelSelectorProps {
  models: ModelInfo[];
  selectedModel: string;
  onSelect: (modelId: string) => void;
  isLoading?: boolean;
  disabled?: boolean;
}

export const ModelSelector: React.FC<ModelSelectorProps> = ({
  models,
  selectedModel,
  onSelect,
  isLoading = false,
  disabled = false,
}) => {
  if (isLoading) {
    return (
      <div className="model-selector loading">
        <select disabled>
          <option>Loading models...</option>
        </select>
      </div>
    );
  }

  if (models.length === 0) {
    return (
      <div className="model-selector empty">
        <select disabled>
          <option>No models available</option>
        </select>
      </div>
    );
  }

  const selectedModelInfo = models.find(m => m.id === selectedModel);

  return (
    <div className="model-selector">
      <select
        value={selectedModel}
        onChange={(e) => onSelect(e.target.value)}
        disabled={disabled}
      >
        {models.map((model) => (
          <option key={model.id} value={model.id}>
            {model.name}
            {model.capabilities?.includes('chat_completion') && ' 💬'}
            {model.isFree && ' 🆓'}
          </option>
        ))}
      </select>
      
      {selectedModelInfo && (
        <div className="model-info">
          <span className="context-window">
            Context: {selectedModelInfo.contextWindow?.toLocaleString() || 'Unknown'} tokens
          </span>
          {selectedModelInfo.capabilities && selectedModelInfo.capabilities.length > 0 && (
            <span className="capabilities">
              {selectedModelInfo.capabilities.join(', ')}
            </span>
          )}
        </div>
      )}
    </div>
  );
};

export default ModelSelector;
