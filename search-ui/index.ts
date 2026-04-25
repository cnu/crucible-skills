/**
 * File Search UI Components
 *
 * React/TypeScript components for file search functionality.
 *
 * Components:
 * - SearchInput: Debounced search input with loading state
 * - SearchResults: Display search results with highlighted excerpts
 * - FileSearch: Complete search component combining input and results
 * - FileSearchModal: Command palette style modal with Cmd/Ctrl+K shortcut
 * - SearchFilters: Filter UI for file type and account filtering
 * - SearchSuggestions: Autocomplete suggestions dropdown
 *
 * Hooks:
 * - useSearch: Hook for making search API calls
 * - useDebounce: Hook for debouncing values
 *
 * Usage:
 *   import { FileSearch, FileSearchModal, SearchFilters, useSearch } from './search-ui';
 *
 *   // Command palette modal (opens with Cmd/Ctrl+K)
 *   <FileSearchModal
 *     apiBaseUrl="/api/v1"
 *     tenantId="tenant-123"
 *     onFileSelect={(result) => navigateToFile(result.id)}
 *   />
 *
 *   // Search with filters
 *   <SearchFilters
 *     filters={filters}
 *     onFiltersChange={setFilters}
 *     availableAccounts={accounts}
 *   />
 *
 *   // Complete search component
 *   <FileSearch
 *     apiBaseUrl="/api/v1"
 *     tenantId="tenant-123"
 *     onFileSelect={(result) => navigateToFile(result.id)}
 *   />
 *
 *   // Individual components
 *   <SearchInput onSearch={(query) => search(query)} debounceMs={200} />
 *   <SearchResults results={results} total={total} query={query} />
 */

export { SearchInput, type SearchInputProps } from './components/SearchInput';
export { SearchResults, type SearchResultsProps } from './components/SearchResults';
export { FileSearch, type FileSearchProps } from './components/FileSearch';
export { FileSearchModal, type FileSearchModalProps } from './components/FileSearchModal';
export { SearchFilters, type SearchFiltersProps } from './components/SearchFilters';
export { SearchSuggestions, type SearchSuggestionsProps } from './components/SearchSuggestions';

export { useSearch, type SearchResult, type SearchFilters, type SearchState, type SearchSuggestion } from './hooks/useSearch';
export { useDebounce } from './hooks/useDebounce';
