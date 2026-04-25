/**
 * Venice Plugin UI Entry Point
 *
 * Registers all pages and components
 */
import { createPluginUI } from '@paperclipai/plugin-sdk';
import { ConfigPanel } from './components/ConfigPanel.js';
import { HealthStatus } from './components/HealthStatus.js';
import { ModelSelector } from './components/ModelSelector.js';
import { ChatInterface } from './components/ChatInterface.js';
export default createPluginUI({
    // Page slots
    pages: {
        config: ConfigPanel,
        models: ModelSelector,
        chat: ChatInterface,
    },
    // Component slots
    components: {
        health: HealthStatus,
    },
});
//# sourceMappingURL=index.js.map