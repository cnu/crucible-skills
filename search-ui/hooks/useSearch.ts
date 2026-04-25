import { useState, useCallback, useRef } from 'react';

export interface SearchFilters {
  file_type?: string;
  account_id?: string;
  date_from?: string;
  date_to?: string;
}

export interface SearchResult {
  id: string;
  file_type: string;
  filename: string;
  account?: {
    id: string;
    name: string;
  };
  excerpt: string;
  highlight_positions: number[][];
  updated_at: string;
}

export interface SearchResponse {
  status: string;
  data: {
    results: SearchResult[];
    total: number;
    query: string;
    filters_applied: Record<string, any>;
    limit: number;
    offset: number;
  };
}

export interface SearchSuggestion {
  type: string;
  filename: string;
  file_type: string;
  preview: string;
}

export interface SearchState {
  results: SearchResult[];
  total: number;
  isLoading: boolean;
  error: string | null;
  query: string;
}

interface UseSearchOptions {
  apiBaseUrl?: string;
  tenantId?: string;
  defaultLimit?: number;
}

/**
 * Hook for file search functionality.
 * 
 * Usage:
 *   const { results, isLoading, error, search } = useSearch({
 *     apiBaseUrl: '/api/v1',
 *     tenantId: 'tenant-123'
 *   });
 *   
 *   // Search with debounced query
 *   search(debouncedQuery, { file_type: 'contract' });
 */
export function useSearch(options: UseSearchOptions = {}) {
  const {
    apiBaseUrl = '/api/v1',
    tenantId = 'default-tenant',
    defaultLimit = 20
  } = options;

  const [state, setState] = useState<SearchState>({
    results: [],
    total: 0,
    isLoading: false,
    error: null,
    query: ''
  });

  const abortControllerRef = useRef<AbortController | null>(null);

  /**
   * Perform a search query.
   */
  const search = useCallback(async (
    query: string,
    filters?: SearchFilters,
    limit: number = defaultLimit,
    offset: number = 0
  ) => {
    if (!query || query.trim().length === 0) {
      setState(prev => ({
        ...prev,
        results: [],
        total: 0,
        query: ''
      }));
      return;
    }

    // Cancel previous request
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }

    abortControllerRef.current = new AbortController();

    setState(prev => ({
      ...prev,
      isLoading: true,
      error: null,
      query: query.trim()
    }));

    try {
      // Build query parameters
      const params = new URLSearchParams({
        q: query.trim(),
        limit: limit.toString(),
        offset: offset.toString()
      });

      if (filters?.file_type) {
        params.append('type', filters.file_type);
      }
      if (filters?.account_id) {
        params.append('account_id', filters.account_id);
      }

      const response = await fetch(
        `${apiBaseUrl}/files/search?${params.toString()}`,
        {
          method: 'GET',
          headers: {
            'Content-Type': 'application/json',
            'X-Tenant-ID': tenantId
          },
          signal: abortControllerRef.current.signal
        }
      );

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(
          errorData.detail || `Search failed: ${response.statusText}`
        );
      }

      const data: SearchResponse = await response.json();

      setState(prev => ({
        ...prev,
        results: data.data.results,
        total: data.data.total,
        isLoading: false,
        error: null
      }));

      return data.data;
    } catch (err) {
      // Don't update state if request was cancelled
      if (err instanceof DOMException && err.name === 'AbortError') {
        return;
      }

      const errorMessage = err instanceof Error ? err.message : 'Search failed';
      
      setState(prev => ({
        ...prev,
        isLoading: false,
        error: errorMessage,
        results: [],
        total: 0
      }));
    }
  }, [apiBaseUrl, tenantId, defaultLimit]);

  /**
   * Get search suggestions for autocomplete.
   */
  const getSuggestions = useCallback(async (
    query: string,
    limit: number = 5
  ): Promise<SearchSuggestion[]> => {
    if (!query || query.trim().length === 0) {
      return [];
    }

    try {
      const params = new URLSearchParams({
        q: query.trim(),
        limit: limit.toString()
      });

      const response = await fetch(
        `${apiBaseUrl}/files/search/suggestions?${params.toString()}`,
        {
          method: 'GET',
          headers: {
            'Content-Type': 'application/json',
            'X-Tenant-ID': tenantId
          }
        }
      );

      if (!response.ok) {
        return [];
      }

      const data = await response.json();
      return data.data.suggestions || [];
    } catch {
      return [];
    }
  }, [apiBaseUrl, tenantId]);

  /**
   * Clear search results.
   */
  const clearSearch = useCallback(() => {
    setState({
      results: [],
      total: 0,
      isLoading: false,
      error: null,
      query: ''
    });
  }, []);

  return {
    ...state,
    search,
    getSuggestions,
    clearSearch
  };
}

export default useSearch;
