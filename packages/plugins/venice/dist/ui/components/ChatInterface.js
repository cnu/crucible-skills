import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
/**
 * ChatInterface Component
 *
 * Chat UI for Venice.ai models
 */
import React, { useState, useRef, useEffect, useCallback } from 'react';
import { useVeniceClient } from '../hooks/useVeniceClient.js';
export function ChatInterface() {
    const { config, chatCompletion, streamChatCompletion } = useVeniceClient();
    const [messages, setMessages] = useState([]);
    const [input, setInput] = useState('');
    const [model, setModel] = useState(config?.defaultModel || 'llama-3.3-70b');
    const [webSearch, setWebSearch] = useState('off');
    const [isStreaming, setIsStreaming] = useState(false);
    const [error, setError] = useState(null);
    const messagesEndRef = useRef(null);
    // Update model when config changes
    useEffect(() => {
        if (config?.defaultModel) {
            setModel(config.defaultModel);
        }
    }, [config?.defaultModel]);
    // Auto-scroll to bottom
    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }, [messages]);
    const handleSend = useCallback(async () => {
        if (!input.trim() || isStreaming || !config?.apiKey)
            return;
        const userMessage = {
            id: Date.now().toString(),
            role: 'user',
            content: input.trim(),
            timestamp: new Date(),
        };
        setMessages(prev => [...prev, userMessage]);
        setInput('');
        setError(null);
        setIsStreaming(true);
        const assistantMessageId = (Date.now() + 1).toString();
        const assistantMessage = {
            id: assistantMessageId,
            role: 'assistant',
            content: '',
            timestamp: new Date(),
        };
        setMessages(prev => [...prev, assistantMessage]);
        try {
            const stream = streamChatCompletion({
                model,
                messages: [...messages, userMessage].map(m => ({
                    role: m.role,
                    content: m.content,
                })),
                venice_parameters: {
                    enable_web_search: webSearch,
                },
            });
            let fullContent = '';
            for await (const chunk of stream) {
                const delta = chunk.choices[0]?.delta?.content || '';
                fullContent += delta;
                setMessages(prev => prev.map(m => m.id === assistantMessageId
                    ? { ...m, content: fullContent }
                    : m));
            }
        }
        catch (err) {
            setError(err instanceof Error ? err.message : 'Failed to get response');
            setMessages(prev => prev.map(m => m.id === assistantMessageId
                ? { ...m, content: 'Error: Failed to generate response' }
                : m));
        }
        finally {
            setIsStreaming(false);
        }
    }, [input, isStreaming, config, messages, model, webSearch, streamChatCompletion]);
    const clearChat = useCallback(() => {
        setMessages([]);
        setError(null);
    }, []);
    const handleKeyDown = useCallback((e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            handleSend();
        }
    }, [handleSend]);
    if (!config?.apiKey) {
        return (_jsxs("div", { style: { padding: '20px' }, children: [_jsx("h2", { children: "Venice Chat" }), _jsx("p", { style: { color: '#666' }, children: "Please configure your API key in the Settings page first." })] }));
    }
    return (_jsxs("div", { style: { display: 'flex', flexDirection: 'column', height: '100%', padding: '20px' }, children: [_jsxs("div", { style: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '15px' }, children: [_jsx("h2", { style: { margin: 0 }, children: "Venice Chat" }), _jsx("button", { onClick: clearChat, disabled: messages.length === 0 || isStreaming, style: {
                            padding: '6px 12px',
                            background: '#dc3545',
                            color: 'white',
                            border: 'none',
                            borderRadius: '4px',
                            cursor: messages.length === 0 || isStreaming ? 'not-allowed' : 'pointer',
                            fontSize: '14px',
                        }, children: "Clear Chat" })] }), _jsxs("div", { style: { display: 'flex', gap: '10px', marginBottom: '15px' }, children: [_jsxs("div", { style: { flex: 1 }, children: [_jsx("label", { style: { display: 'block', fontSize: '12px', marginBottom: '3px', color: '#666' }, children: "Model" }), _jsx("input", { type: "text", value: model, onChange: (e) => setModel(e.target.value), style: {
                                    width: '100%',
                                    padding: '6px 10px',
                                    borderRadius: '4px',
                                    border: '1px solid #ddd',
                                    fontSize: '14px',
                                } })] }), _jsxs("div", { children: [_jsx("label", { style: { display: 'block', fontSize: '12px', marginBottom: '3px', color: '#666' }, children: "Web Search" }), _jsxs("select", { value: webSearch, onChange: (e) => setWebSearch(e.target.value), style: {
                                    padding: '6px 10px',
                                    borderRadius: '4px',
                                    border: '1px solid #ddd',
                                    fontSize: '14px',
                                }, children: [_jsx("option", { value: "off", children: "Off" }), _jsx("option", { value: "on", children: "On" }), _jsx("option", { value: "auto", children: "Auto" })] })] })] }), error && (_jsxs("div", { style: {
                    padding: '10px',
                    background: '#fee',
                    border: '1px solid #fcc',
                    borderRadius: '4px',
                    marginBottom: '15px',
                    color: '#c00'
                }, children: ["Error: ", error] })), _jsxs("div", { style: {
                    flex: 1,
                    overflowY: 'auto',
                    border: '1px solid #ddd',
                    borderRadius: '8px',
                    padding: '15px',
                    marginBottom: '15px',
                    background: '#f8f9fa',
                }, children: [messages.length === 0 ? (_jsx("div", { style: { textAlign: 'center', color: '#999', paddingTop: '50px' }, children: "Start a conversation by typing a message below." })) : (messages.map((message) => (_jsxs("div", { style: {
                            marginBottom: '15px',
                            display: 'flex',
                            flexDirection: 'column',
                            alignItems: message.role === 'user' ? 'flex-end' : 'flex-start',
                        }, children: [_jsx("div", { style: {
                                    maxWidth: '80%',
                                    padding: '10px 15px',
                                    borderRadius: '15px',
                                    background: message.role === 'user' ? '#007bff' : '#fff',
                                    color: message.role === 'user' ? '#fff' : '#333',
                                    border: message.role === 'user' ? 'none' : '1px solid #ddd',
                                    whiteSpace: 'pre-wrap',
                                    wordBreak: 'break-word',
                                }, children: message.content || (isStreaming && message.role === 'assistant' ? '...' : '') }), _jsx("span", { style: { fontSize: '11px', color: '#999', marginTop: '3px' }, children: message.timestamp.toLocaleTimeString() })] }, message.id)))), _jsx("div", { ref: messagesEndRef })] }), _jsxs("div", { style: { display: 'flex', gap: '10px' }, children: [_jsx("textarea", { value: input, onChange: (e) => setInput(e.target.value), onKeyDown: handleKeyDown, placeholder: "Type your message... (Enter to send, Shift+Enter for new line)", disabled: isStreaming, style: {
                            flex: 1,
                            padding: '10px',
                            borderRadius: '4px',
                            border: '1px solid #ddd',
                            resize: 'none',
                            minHeight: '50px',
                            maxHeight: '150px',
                            fontSize: '14px',
                        }, rows: 2 }), _jsx("button", { onClick: handleSend, disabled: !input.trim() || isStreaming, style: {
                            padding: '10px 20px',
                            background: !input.trim() || isStreaming ? '#ccc' : '#007bff',
                            color: 'white',
                            border: 'none',
                            borderRadius: '4px',
                            cursor: !input.trim() || isStreaming ? 'not-allowed' : 'pointer',
                            fontSize: '14px',
                        }, children: isStreaming ? '...' : 'Send' })] })] }));
}
//# sourceMappingURL=ChatInterface.js.map