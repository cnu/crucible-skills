import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
/**
 * ConfigPanel Component
 *
 * Configuration UI for Venice API settings
 */
import React, { useState, useCallback } from 'react';
import { useVeniceClient } from '../hooks/useVeniceClient.js';
export function ConfigPanel() {
    const { config, saveConfig, isLoading, error } = useVeniceClient();
    const [apiKey, setApiKey] = useState(config?.apiKey || '');
    const [baseUrl, setBaseUrl] = useState(config?.baseUrl || 'https://api.venice.ai/api/v1');
    const [defaultModel, setDefaultModel] = useState(config?.defaultModel || 'llama-3.3-70b');
    const [saveSuccess, setSaveSuccess] = useState(false);
    // Venice parameters
    const [veniceParams, setVeniceParams] = useState({
        include_venice_system_prompt: false,
        enable_web_search: 'off',
        enable_web_citations: false,
        enable_web_scraping: false,
        strip_thinking_response: false,
        disable_thinking: false,
        character_slug: '',
        ...config?.defaultParameters,
    });
    const updateVeniceParam = useCallback((key, value) => {
        setVeniceParams(prev => ({ ...prev, [key]: value }));
        setSaveSuccess(false);
    }, []);
    const handleSave = useCallback(async () => {
        setSaveSuccess(false);
        const newConfig = {
            apiKey,
            baseUrl,
            defaultModel,
            defaultParameters: veniceParams,
        };
        try {
            await saveConfig(newConfig);
            setSaveSuccess(true);
        }
        catch (err) {
            // Error is handled by the hook
        }
    }, [apiKey, baseUrl, defaultModel, veniceParams, saveConfig]);
    const isValid = apiKey.length >= 20;
    return (_jsxs("div", { style: { padding: '20px', maxWidth: '600px' }, children: [_jsx("h2", { children: "Venice.ai Configuration" }), error && (_jsxs("div", { style: {
                    padding: '10px',
                    background: '#fee',
                    border: '1px solid #fcc',
                    borderRadius: '4px',
                    marginBottom: '15px',
                    color: '#c00'
                }, children: ["Error: ", error] })), saveSuccess && (_jsx("div", { style: {
                    padding: '10px',
                    background: '#efe',
                    border: '1px solid #cfc',
                    borderRadius: '4px',
                    marginBottom: '15px',
                    color: '#0c0'
                }, children: "Configuration saved successfully!" })), _jsxs("div", { style: { marginBottom: '20px' }, children: [_jsx("label", { style: { display: 'block', marginBottom: '5px', fontWeight: 'bold' }, children: "API Key *" }), _jsx("input", { type: "password", value: apiKey, onChange: (e) => { setApiKey(e.target.value); setSaveSuccess(false); }, placeholder: "Enter your Venice.ai API key", style: {
                            width: '100%',
                            padding: '8px',
                            borderRadius: '4px',
                            border: '1px solid #ccc',
                        } }), _jsxs("small", { style: { color: '#666' }, children: ["Get your API key from", ' ', _jsx("a", { href: "https://venice.ai/settings/api", target: "_blank", rel: "noopener noreferrer", children: "venice.ai/settings/api" })] })] }), _jsxs("div", { style: { marginBottom: '20px' }, children: [_jsx("label", { style: { display: 'block', marginBottom: '5px', fontWeight: 'bold' }, children: "Base URL" }), _jsx("input", { type: "text", value: baseUrl, onChange: (e) => { setBaseUrl(e.target.value); setSaveSuccess(false); }, placeholder: "https://api.venice.ai/api/v1", style: {
                            width: '100%',
                            padding: '8px',
                            borderRadius: '4px',
                            border: '1px solid #ccc',
                        } })] }), _jsxs("div", { style: { marginBottom: '20px' }, children: [_jsx("label", { style: { display: 'block', marginBottom: '5px', fontWeight: 'bold' }, children: "Default Model" }), _jsx("input", { type: "text", value: defaultModel, onChange: (e) => { setDefaultModel(e.target.value); setSaveSuccess(false); }, placeholder: "llama-3.3-70b", style: {
                            width: '100%',
                            padding: '8px',
                            borderRadius: '4px',
                            border: '1px solid #ccc',
                        } })] }), _jsxs("div", { style: { marginBottom: '20px' }, children: [_jsx("h3", { children: "Venice-Specific Parameters" }), _jsx("div", { style: { marginBottom: '10px' }, children: _jsxs("label", { style: { display: 'flex', alignItems: 'center', cursor: 'pointer' }, children: [_jsx("input", { type: "checkbox", checked: veniceParams.include_venice_system_prompt, onChange: (e) => updateVeniceParam('include_venice_system_prompt', e.target.checked), style: { marginRight: '8px' } }), "Include Venice System Prompt"] }) }), _jsxs("div", { style: { marginBottom: '10px' }, children: [_jsx("label", { style: { display: 'block', marginBottom: '5px' }, children: "Enable Web Search" }), _jsxs("select", { value: veniceParams.enable_web_search, onChange: (e) => updateVeniceParam('enable_web_search', e.target.value), style: {
                                    width: '100%',
                                    padding: '8px',
                                    borderRadius: '4px',
                                    border: '1px solid #ccc',
                                }, children: [_jsx("option", { value: "off", children: "Off" }), _jsx("option", { value: "on", children: "On" }), _jsx("option", { value: "auto", children: "Auto" })] })] }), _jsx("div", { style: { marginBottom: '10px' }, children: _jsxs("label", { style: { display: 'flex', alignItems: 'center', cursor: 'pointer' }, children: [_jsx("input", { type: "checkbox", checked: veniceParams.enable_web_citations, onChange: (e) => updateVeniceParam('enable_web_citations', e.target.checked), style: { marginRight: '8px' } }), "Enable Web Citations"] }) }), _jsx("div", { style: { marginBottom: '10px' }, children: _jsxs("label", { style: { display: 'flex', alignItems: 'center', cursor: 'pointer' }, children: [_jsx("input", { type: "checkbox", checked: veniceParams.enable_web_scraping, onChange: (e) => updateVeniceParam('enable_web_scraping', e.target.checked), style: { marginRight: '8px' } }), "Enable Web Scraping"] }) }), _jsx("div", { style: { marginBottom: '10px' }, children: _jsxs("label", { style: { display: 'flex', alignItems: 'center', cursor: 'pointer' }, children: [_jsx("input", { type: "checkbox", checked: veniceParams.strip_thinking_response, onChange: (e) => updateVeniceParam('strip_thinking_response', e.target.checked), style: { marginRight: '8px' } }), "Strip Thinking Response"] }) }), _jsx("div", { style: { marginBottom: '10px' }, children: _jsxs("label", { style: { display: 'flex', alignItems: 'center', cursor: 'pointer' }, children: [_jsx("input", { type: "checkbox", checked: veniceParams.disable_thinking, onChange: (e) => updateVeniceParam('disable_thinking', e.target.checked), style: { marginRight: '8px' } }), "Disable Thinking"] }) }), _jsxs("div", { style: { marginBottom: '10px' }, children: [_jsx("label", { style: { display: 'block', marginBottom: '5px' }, children: "Character Slug (Optional)" }), _jsx("input", { type: "text", value: veniceParams.character_slug || '', onChange: (e) => updateVeniceParam('character_slug', e.target.value || undefined), placeholder: "Enter Venice character slug", style: {
                                    width: '100%',
                                    padding: '8px',
                                    borderRadius: '4px',
                                    border: '1px solid #ccc',
                                } })] })] }), _jsx("button", { onClick: handleSave, disabled: !isValid || isLoading, style: {
                    padding: '10px 20px',
                    background: isValid ? '#007bff' : '#ccc',
                    color: 'white',
                    border: 'none',
                    borderRadius: '4px',
                    cursor: isValid && !isLoading ? 'pointer' : 'not-allowed',
                    opacity: isLoading ? 0.7 : 1,
                }, children: isLoading ? 'Saving...' : 'Save Configuration' })] }));
}
//# sourceMappingURL=ConfigPanel.js.map