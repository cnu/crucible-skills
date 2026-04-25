/**
 * useModels Hook
 *
 * React hook for fetching and managing Venice models
 */
import type { VeniceModel } from '../../lib/types.js';
interface UseModelsReturn {
    models: VeniceModel[];
    isLoading: boolean;
    error: string | null;
    refresh: () => Promise<void>;
}
export declare function useModels(): UseModelsReturn;
export {};
//# sourceMappingURL=useModels.d.ts.map