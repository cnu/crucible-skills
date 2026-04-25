import React, { useState, useCallback } from 'react';
import { SearchInput } from './SearchInput';
import { SearchResults } from './SearchResults';
import { SearchFilters } from './SearchFilters';
import { useSearch, SearchFilters as SearchFiltersType, SearchResult } from '../hooks/useSearch';

export interface FileSearchProps {
  /** API base URL */
  apiBaseUrl?: string;
  /** Tenant ID for scoping */
  tenantId?: string;
  /** Debounce delay in ms */
  debounceMs?: number;
  /** Callback when a file is selected */
  onFileSelect?: (result: SearchResult) => void;
  /** Initial filters */
  initialFilters?: SearchFiltersType;
  /** Additional CSS class */
  className?: string;
  /** Placeholder text */
  placeholder?: string;
  /** Whether to show filter UI */
  showFilters?: boolean;
  /** Available accounts for filtering */
  availableAccounts?: Array<{ id: string; name: string }>;
  /** Available file types for filtering (defaults to standard types) */
  availableFileTypes?: Array<{ value: string; label: string }>;
}

/**
 * Complete file search component with input and results.
 *
 * This component combines SearchInput, SearchResults, and optionally
 * SearchFilters with the useSearch hook to provide a complete search experience.
 *
 * Features:
 * - Debounced search input (200ms default)
 * - Real-time search results
 * - Highlighted text excerpts
 * - File type indicators
 * - Click to select
 * - Optional filter UI for file type and account
 *
 * Usage:
 *   <FileSearch
 *     apiBaseUrl="/api/v1"
 *     tenantId="tenant-123"
 *     onFileSelect={(result) => console.log('Selected:', result)}
 *     showFilters
 *     availableAccounts={[{ id: '1', name: 'Acme Corp' }]}
 *   />
 */
export const FileSearch: React.FC<FileSearchProps> = ({
  apiBaseUrl = '/api/v1',
  tenantId = 'default-tenant',
  debounceMs = 200,
  onFileSelect,
  initialFilters = {},
  className = '',
  placeholder = 'Search files...',
  showFilters = false,
  availableAccounts = [],
  availableFileTypes
}) => {
  const [filters, setFilters] = useState<SearchFiltersType>(initialFilters);

  const {
    results,
    total,
    isLoading,
    error,
    query,
    search,
    clearSearch
  } = useSearch({
    apiBaseUrl,
    tenantId,
    defaultLimit: 20
  });

  /**
   * Handle search input changes (debounced).
   */
  const handleSearch = useCallback((searchQuery: string) => {
    if (searchQuery.trim().length === 0) {
      clearSearch();
    } else {
      search(searchQuery, filters);
    }
  }, [search, filters, clearSearch]);

  /**
   * Handle file selection.
   */
  const handleResultClick = useCallback((result: SearchResult) => {
    onFileSelect?.(result);
  }, [onFileSelect]);

  /**
   * Handle load more for pagination.
   */
  const handleLoadMore = useCallback(() => {
    if (query) {
      search(query, filters, 20, results.length);
    }
  }, [query, filters, results.length, search]);

  return (
    <div className={`file-search ${className}`} style={containerStyles}>
      {/* Search input */}
      <div style={inputContainerStyles}>
        <SearchInput
          onSearch={handleSearch}
          debounceMs={debounceMs}
          placeholder={placeholder}
          isLoading={isLoading}
          autoFocus
        />
      </div>

      {/* Filter UI */}
      {showFilters && (
        <SearchFilters
          filters={filters}
          onFiltersChange={setFilters}
          availableAccounts={availableAccounts}
          availableFileTypes={availableFileTypes}
          disabled={isLoading}
        />
      )}

      {/* Error message */}
      {error && (
        <div style={errorStyles} role="alert">
          <span style={errorIconStyles}>⚠️</span>
          {error}
        </div>
      )}

      {/* Search results */}
      <div style={resultsContainerStyles}>
        <SearchResults
          results={results}
          total={total}
          query={query}
          isLoading={isLoading}
          onResultClick={handleResultClick}
          offset={0}
          onLoadMore={handleLoadMore}
        />
      </div>
    </div>
  );
};

// Container styles
const containerStyles: React.CSSProperties = {
  display: 'flex',
  flexDirection: 'column',
  width: '100%',
  maxWidth: '800px',
  backgroundColor: '#ffffff',
  borderRadius: '12px',
  boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06)',
  overflow: 'hidden'
};

const inputContainerStyles: React.CSSProperties = {
  padding: '16px',
  borderBottom: '1px solid #e2e8f0'
};

const resultsContainerStyles: React.CSSProperties = {
  maxHeight: '500px',
  overflowY: 'auto'
};

const errorStyles: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  gap: '8px',
  padding: '12px 16px',
  backgroundColor: '#fef2f2',
  borderBottom: '1px solid #fecaca',
  color: '#dc2626',
  fontSize: '14px'
};

const errorIconStyles: React.CSSProperties = {
  fontSize: '16px'
};

export default FileSearch;
