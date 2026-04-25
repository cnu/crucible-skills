import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
/**
 * ModelSelector Component
 *
 * Model selection and browsing UI
 */
import React, { useState, useMemo } from 'react';
import { useVeniceClient } from '../hooks/useVeniceClient.js';
import { useModels } from '../hooks/useModels.js';
function ModelCard({ model }) {
    const capabilities = [
        model.capabilities.chat_completion && 'Chat',
        model.capabilities.image_generation && 'Image',
        model.capabilities.vision && 'Vision',
        model.capabilities.tools && 'Tools',
        model.capabilities.audio && 'Audio',
    ].filter(Boolean);
    const formatContextWindow = (tokens) => {
        if (!tokens)
            return 'Unknown';
        if (tokens >= 1000000)
            return `${(tokens / 1000000).toFixed(1)}M`;
        if (tokens >= 1000)
            return `${(tokens / 1000).toFixed(0)}K`;
        return tokens.toString();
    };
    return (_jsxs("div", { style: {
            border: '1px solid #ddd',
            borderRadius: '8px',
            padding: '15px',
            background: '#fff',
        }, children: [_jsx("div", { style: { fontWeight: 'bold', fontSize: '16px', marginBottom: '5px' }, children: model.name || model.id }), _jsxs("div", { style: { fontSize: '12px', color: '#666', marginBottom: '10px' }, children: ["ID: ", model.id] }), model.description && (_jsx("div", { style: { fontSize: '14px', color: '#333', marginBottom: '10px' }, children: model.description })), _jsx("div", { style: { display: 'flex', flexWrap: 'wrap', gap: '5px', marginBottom: '10px' }, children: capabilities.map(cap => (_jsx("span", { style: {
                        padding: '2px 8px',
                        background: '#e9ecef',
                        borderRadius: '12px',
                        fontSize: '12px',
                    }, children: cap }, cap))) }), _jsxs("div", { style: { fontSize: '13px', color: '#666' }, children: ["Context: ", formatContextWindow(model.context_window), " tokens", model.max_tokens && ` | Max: ${formatContextWindow(model.max_tokens)}`] })] }));
}
export function ModelSelector() {
    const { config } = useVeniceClient();
    const { models, isLoading, error, refresh } = useModels();
    const [searchQuery, setSearchQuery] = useState('');
    const filteredModels = useMemo(() => {
        if (!searchQuery.trim())
            return models;
        const query = searchQuery.toLowerCase();
        return models.filter(model => {
            const searchable = [
                model.id,
                model.name || '',
                model.description || '',
            ].join(' ').toLowerCase();
            return searchable.includes(query);
        });
    }, [models, searchQuery]);
    // Sort by chat capability first
    const sortedModels = useMemo(() => {
        return [...filteredModels].sort((a, b) => {
            const aChat = a.capabilities.chat_completion ? 1 : 0;
            const bChat = b.capabilities.chat_completion ? 1 : 0;
            return bChat - aChat;
        });
    }, [filteredModels]);
    if (!config?.apiKey) {
        return (_jsxs("div", { style: { padding: '20px' }, children: [_jsx("h2", { children: "Venice Models" }), _jsx("p", { style: { color: '#666' }, children: "Please configure your API key in the Settings page first." })] }));
    }
    return (_jsxs("div", { style: { padding: '20px' }, children: [_jsxs("div", { style: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px' }, children: [_jsx("h2", { style: { margin: 0 }, children: "Venice Models" }), _jsx("button", { onClick: refresh, disabled: isLoading, style: {
                            padding: '8px 16px',
                            background: '#007bff',
                            color: 'white',
                            border: 'none',
                            borderRadius: '4px',
                            cursor: isLoading ? 'not-allowed' : 'pointer',
                        }, children: isLoading ? 'Loading...' : 'Refresh' })] }), _jsx("div", { style: { marginBottom: '20px' }, children: _jsx("input", { type: "text", value: searchQuery, onChange: (e) => setSearchQuery(e.target.value), placeholder: "Search models...", style: {
                        width: '100%',
                        maxWidth: '400px',
                        padding: '10px',
                        borderRadius: '4px',
                        border: '1px solid #ddd',
                        fontSize: '14px',
                    } }) }), error && (_jsxs("div", { style: {
                    padding: '10px',
                    background: '#fee',
                    border: '1px solid #fcc',
                    borderRadius: '4px',
                    marginBottom: '15px',
                    color: '#c00'
                }, children: ["Error: ", error] })), _jsxs("div", { style: { marginBottom: '10px', color: '#666' }, children: ["Showing ", sortedModels.length, " of ", models.length, " models"] }), _jsx("div", { style: {
                    display: 'grid',
                    gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))',
                    gap: '15px',
                }, children: sortedModels.map(model => (_jsx(ModelCard, { model: model }, model.id))) }), sortedModels.length === 0 && !isLoading && (_jsx("div", { style: { textAlign: 'center', padding: '40px', color: '#666' }, children: "No models found matching your search." }))] }));
}
//# sourceMappingURL=ModelSelector.js.map