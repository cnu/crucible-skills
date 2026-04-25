import React, { useState, useCallback, useEffect, useRef } from 'react';
import { useSearch, SearchSuggestion } from '../hooks/useSearch';

export interface SearchSuggestionsProps {
  /** API base URL */
  apiBaseUrl?: string;
  /** Tenant ID for scoping */
  tenantId?: string;
  /** Current search query */
  query: string;
  /** Debounce delay in ms */
  debounceMs?: number;
  /** Maximum number of suggestions */
  limit?: number;
  /** Callback when a suggestion is selected */
  onSuggestionSelect?: (suggestion: SearchSuggestion) => void;
  /** Callback when Enter is pressed on a suggestion */
  onSubmit?: (query: string) => void;
  /** Whether suggestions are visible */
  isOpen?: boolean;
  /** Callback to close suggestions */
  onClose?: () => void;
  /** Additional CSS class */
  className?: string;
}

/**
 * Search suggestions/autocomplete dropdown component.
 *
 * Features:
 * - Debounced suggestion fetching
 * - Keyboard navigation (↑↓ arrows)
 * - Enter to select
 * - Escape to close
 * - Grouped by file type
 * - File type icons
 *
 * Usage:
 *   <SearchSuggestions
 *     apiBaseUrl="/api/v1"
 *     tenantId="tenant-123"
 *     query={searchQuery}
 *     isOpen={showSuggestions}
 *     onSuggestionSelect={(suggestion) => {
 *       navigateToFile(suggestion.filename);
 *     }}
 *     onClose={() => setShowSuggestions(false)}
 *   />
 */
export const SearchSuggestions: React.FC<SearchSuggestionsProps> = ({
  apiBaseUrl = '/api/v1',
  tenantId = 'default-tenant',
  query,
  debounceMs = 150,
  limit = 5,
  onSuggestionSelect,
  onSubmit,
  isOpen = false,
  onClose,
  className = ''
}) => {
  const { getSuggestions } = useSearch({ apiBaseUrl, tenantId });
  const [suggestions, setSuggestions] = useState<SearchSuggestion[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [selectedIndex, setSelectedIndex] = useState(-1);
  const containerRef = useRef<HTMLDivElement>(null);
  const debounceTimerRef = useRef<NodeJS.Timeout | null>(null);

  /**
   * Fetch suggestions when query changes.
   */
  useEffect(() => {
    if (!isOpen || !query || query.trim().length === 0) {
      setSuggestions([]);
      setSelectedIndex(-1);
      return;
    }

    // Clear previous timer
    if (debounceTimerRef.current) {
      clearTimeout(debounceTimerRef.current);
    }

    setIsLoading(true);

    // Debounce the API call
    debounceTimerRef.current = setTimeout(async () => {
      try {
        const results = await getSuggestions(query, limit);
        setSuggestions(results);
        setSelectedIndex(-1);
      } catch {
        setSuggestions([]);
      } finally {
        setIsLoading(false);
      }
    }, debounceMs);

    return () => {
      if (debounceTimerRef.current) {
        clearTimeout(debounceTimerRef.current);
      }
    };
  }, [query, isOpen, limit, getSuggestions, debounceMs]);

  /**
   * Handle keyboard navigation.
   */
  useEffect(() => {
    if (!isOpen) return;

    const handleKeyDown = (e: KeyboardEvent) => {
      switch (e.key) {
        case 'ArrowDown':
          e.preventDefault();
          setSelectedIndex(prev =>
            prev < suggestions.length - 1 ? prev + 1 : prev
          );
          break;
        case 'ArrowUp':
          e.preventDefault();
          setSelectedIndex(prev => (prev > 0 ? prev - 1 : -1));
          break;
        case 'Enter':
          e.preventDefault();
          if (selectedIndex >= 0 && suggestions[selectedIndex]) {
            onSuggestionSelect?.(suggestions[selectedIndex]);
            onClose?.();
          } else if (query) {
            onSubmit?.(query);
            onClose?.();
          }
          break;
        case 'Escape':
          e.preventDefault();
          onClose?.();
          break;
      }
    };

    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, suggestions, selectedIndex, onSuggestionSelect, onSubmit, onClose, query]);

  /**
   * Handle suggestion click.
   */
  const handleSuggestionClick = useCallback((suggestion: SearchSuggestion) => {
    onSuggestionSelect?.(suggestion);
    onClose?.();
  }, [onSuggestionSelect, onClose]);

  /**
   * Get icon for file type.
   */
  const getFileTypeIcon = useCallback((fileType: string): string => {
    const icons: Record<string, string> = {
      contract: '📄',
      transcript: '🎙️',
      document: '📃',
      pdf: '📕',
      note: '📝',
      default: '📎'
    };
    return icons[fileType.toLowerCase()] || icons.default;
  }, []);

  /**
   * Group suggestions by file type.
   */
  const groupedSuggestions = suggestions.reduce((groups, suggestion) => {
    const type = suggestion.file_type || 'Other';
    if (!groups[type]) {
      groups[type] = [];
    }
    groups[type].push(suggestion);
    return groups;
  }, {} as Record<string, SearchSuggestion[]>);

  if (!isOpen || (!isLoading && suggestions.length === 0 && query.length > 0)) {
    return null;
  }

  return (
    <div
      ref={containerRef}
      className={`search-suggestions ${className}`}
      style={containerStyles}
      role="listbox"
      aria-label="Search suggestions"
    >
      {isLoading ? (
        <div style={loadingStyles}>
          <div style={spinnerStyles}>
            <svg
              width="16"
              height="16"
              viewBox="0 0 16 16"
              fill="none"
              xmlns="http://www.w3.org/2000/svg"
              style={{ animation: 'spin 1s linear infinite' }}
            >
              <circle
                cx="8"
                cy="8"
                r="6"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeDasharray="30"
                strokeDashoffset="10"
              />
            </svg>
          </div>
          <span style={loadingTextStyles}>Loading suggestions...</span>
        </div>
      ) : suggestions.length === 0 ? (
        <div style={emptyStyles}>
          <span style={emptyIconStyles}>🔍</span>
          <span style={emptyTextStyles}>No suggestions found</span>
        </div>
      ) : (
        <div style={listStyles}>
          {Object.entries(groupedSuggestions).map(([fileType, typeSuggestions]) => (
            <div key={fileType} style={groupStyles}>
              <div style={groupHeaderStyles}>
                <span style={groupIconStyles}>{getFileTypeIcon(fileType)}</span>
                <span style={groupNameStyles}>{fileType}</span>
                <span style={groupCountStyles}>({typeSuggestions.length})</span>
              </div>
              {typeSuggestions.map((suggestion, index) => {
                const globalIndex = suggestions.indexOf(suggestion);
                const isSelected = globalIndex === selectedIndex;

                return (
                  <div
                    key={`${suggestion.filename}-${index}`}
                    style={{
                      ...suggestionStyles,
                      ...(isSelected ? suggestionSelectedStyles : {})
                    }}
                    role="option"
                    aria-selected={isSelected}
                    onClick={() => handleSuggestionClick(suggestion)}
                    onMouseEnter={() => setSelectedIndex(globalIndex)}
                  >
                    <span style={suggestionFilenameStyles}>
                      {suggestion.filename}
                    </span>
                    {suggestion.preview && (
                      <span style={suggestionPreviewStyles}>
                        {suggestion.preview}
                      </span>
                    )}
                  </div>
                );
              })}
            </div>
          ))}
        </div>
      )}

      <style>{`
        @keyframes spin {
          from { transform: rotate(0deg); }
          to { transform: rotate(360deg); }
        }
      `}</style>
    </div>
  );
};

// Styles
const containerStyles: React.CSSProperties = {
  position: 'absolute',
  top: '100%',
  left: 0,
  right: 0,
  marginTop: '4px',
  backgroundColor: '#ffffff',
  border: '1px solid #e2e8f0',
  borderRadius: '8px',
  boxShadow: '0 10px 15px -3px rgba(0, 0, 0, 0.1)',
  maxHeight: '300px',
  overflowY: 'auto',
  zIndex: 100
};

const loadingStyles: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  gap: '8px',
  padding: '16px'
};

const spinnerStyles: React.CSSProperties = {
  color: '#3b82f6'
};

const loadingTextStyles: React.CSSProperties = {
  fontSize: '14px',
  color: '#64748b'
};

const emptyStyles: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  gap: '8px',
  padding: '16px'
};

const emptyIconStyles: React.CSSProperties = {
  fontSize: '16px'
};

const emptyTextStyles: React.CSSProperties = {
  fontSize: '14px',
  color: '#64748b'
};

const listStyles: React.CSSProperties = {
  padding: '8px 0'
};

const groupStyles: React.CSSProperties = {
  marginBottom: '8px'
};

const groupHeaderStyles: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  gap: '6px',
  padding: '8px 12px',
  fontSize: '12px',
  fontWeight: 600,
  color: '#64748b',
  textTransform: 'uppercase',
  letterSpacing: '0.5px'
};

const groupIconStyles: React.CSSProperties = {
  fontSize: '14px'
};

const groupNameStyles: React.CSSProperties = {};

const groupCountStyles: React.CSSProperties = {
  color: '#94a3b8',
  fontWeight: 400
};

const suggestionStyles: React.CSSProperties = {
  padding: '8px 12px',
  cursor: 'pointer',
  display: 'flex',
  flexDirection: 'column',
  gap: '2px',
  transition: 'background-color 0.15s'
};

const suggestionSelectedStyles: React.CSSProperties = {
  backgroundColor: '#eff6ff'
};

const suggestionFilenameStyles: React.CSSProperties = {
  fontSize: '14px',
  fontWeight: 500,
  color: '#1e293b'
};

const suggestionPreviewStyles: React.CSSProperties = {
  fontSize: '12px',
  color: '#64748b',
  whiteSpace: 'nowrap',
  overflow: 'hidden',
  textOverflow: 'ellipsis'
};

export default SearchSuggestions;
