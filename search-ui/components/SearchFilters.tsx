import React, { useCallback } from 'react';
import { SearchFilters as SearchFiltersType } from '../hooks/useSearch';

export interface SearchFiltersProps {
  /** Current filter values */
  filters: SearchFiltersType;
  /** Callback when filters change */
  onFiltersChange: (filters: SearchFiltersType) => void;
  /** Available file types for filtering */
  availableFileTypes?: Array<{ value: string; label: string }>;
  /** Available accounts for filtering */
  availableAccounts?: Array<{ id: string; name: string }>;
  /** Additional CSS class */
  className?: string;
  /** Whether filters are disabled */
  disabled?: boolean;
}

const DEFAULT_FILE_TYPES = [
  { value: 'contract', label: 'Contract' },
  { value: 'transcript', label: 'Transcript' },
  { value: 'document', label: 'Document' },
  { value: 'pdf', label: 'PDF' },
  { value: 'note', label: 'Note' }
];

/**
 * Search filters component for file type and account filtering.
 *
 * Features:
 * - Filter by file type (contract, transcript, document, note, pdf)
 * - Filter by account association
 * - Clear all filters button
 * - Active filter badges
 *
 * Usage:
 *   <SearchFilters
 *     filters={{ file_type: 'contract', account_id: '123' }}
 *     onFiltersChange={(newFilters) => setFilters(newFilters)}
 *     availableAccounts={[{ id: '123', name: 'Acme Corp' }]}
 *   />
 */
export const SearchFilters: React.FC<SearchFiltersProps> = ({
  filters,
  onFiltersChange,
  availableFileTypes = DEFAULT_FILE_TYPES,
  availableAccounts = [],
  className = '',
  disabled = false
}) => {
  /**
   * Handle file type selection.
   */
  const handleFileTypeChange = useCallback((e: React.ChangeEvent<HTMLSelectElement>) => {
    const value = e.target.value;
    onFiltersChange({
      ...filters,
      file_type: value || undefined
    });
  }, [filters, onFiltersChange]);

  /**
   * Handle account selection.
   */
  const handleAccountChange = useCallback((e: React.ChangeEvent<HTMLSelectElement>) => {
    const value = e.target.value;
    onFiltersChange({
      ...filters,
      account_id: value || undefined
    });
  }, [filters, onFiltersChange]);

  /**
   * Handle date from change.
   */
  const handleDateFromChange = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    const value = e.target.value;
    onFiltersChange({
      ...filters,
      date_from: value || undefined
    });
  }, [filters, onFiltersChange]);

  /**
   * Handle date to change.
   */
  const handleDateToChange = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    const value = e.target.value;
    onFiltersChange({
      ...filters,
      date_to: value || undefined
    });
  }, [filters, onFiltersChange]);

  /**
   * Clear all filters.
   */
  const handleClearFilters = useCallback(() => {
    onFiltersChange({});
  }, [onFiltersChange]);

  /**
   * Check if any filters are active.
   */
  const hasActiveFilters = filters.file_type || filters.account_id || filters.date_from || filters.date_to;

  return (
    <div className={`search-filters ${className}`} style={containerStyles}>
      {/* Filter row */}
      <div style={filtersRowStyles}>
        {/* File type filter */}
        <div style={filterGroupStyles}>
          <label htmlFor="file-type-filter" style={labelStyles}>
            File Type
          </label>
          <select
            id="file-type-filter"
            value={filters.file_type || ''}
            onChange={handleFileTypeChange}
            disabled={disabled}
            style={selectStyles}
            aria-label="Filter by file type"
          >
            <option value="">All types</option>
            {availableFileTypes.map(type => (
              <option key={type.value} value={type.value}>
                {type.label}
              </option>
            ))}
          </select>
        </div>

        {/* Account filter */}
        {availableAccounts.length > 0 && (
          <div style={filterGroupStyles}>
            <label htmlFor="account-filter" style={labelStyles}>
              Account
            </label>
            <select
              id="account-filter"
              value={filters.account_id || ''}
              onChange={handleAccountChange}
              disabled={disabled}
              style={selectStyles}
              aria-label="Filter by account"
            >
              <option value="">All accounts</option>
              {availableAccounts.map(account => (
                <option key={account.id} value={account.id}>
                  {account.name}
                </option>
              ))}
            </select>
          </div>
        )}

        {/* Date range filters */}
        <div style={filterGroupStyles}>
          <label htmlFor="date-from-filter" style={labelStyles}>
            From Date
          </label>
          <input
            id="date-from-filter"
            type="date"
            value={filters.date_from || ''}
            onChange={handleDateFromChange}
            disabled={disabled}
            style={dateInputStyles}
            aria-label="Filter by start date"
          />
        </div>

        <div style={filterGroupStyles}>
          <label htmlFor="date-to-filter" style={labelStyles}>
            To Date
          </label>
          <input
            id="date-to-filter"
            type="date"
            value={filters.date_to || ''}
            onChange={handleDateToChange}
            disabled={disabled}
            style={dateInputStyles}
            aria-label="Filter by end date"
          />
        </div>

        {/* Clear filters button */}
        {hasActiveFilters && (
          <div style={clearButtonContainerStyles}>
            <button
              onClick={handleClearFilters}
              disabled={disabled}
              style={clearButtonStyles}
              type="button"
              aria-label="Clear all filters"
            >
              <svg
                width="14"
                height="14"
                viewBox="0 0 14 14"
                fill="none"
                xmlns="http://www.w3.org/2000/svg"
                style={{ marginRight: '4px' }}
              >
                <path
                  d="M10.5 3.5L3.5 10.5"
                  stroke="currentColor"
                  strokeWidth="1.5"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
                <path
                  d="M3.5 3.5L10.5 10.5"
                  stroke="currentColor"
                  strokeWidth="1.5"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
              Clear
            </button>
          </div>
        )}
      </div>

      {/* Active filter badges */}
      {hasActiveFilters && (
        <div style={badgesContainerStyles}>
          {filters.file_type && (
            <span style={badgeStyles}>
              Type: {availableFileTypes.find(t => t.value === filters.file_type)?.label || filters.file_type}
              <button
                onClick={() => onFiltersChange({ ...filters, file_type: undefined })}
                style={badgeRemoveStyles}
                aria-label="Remove file type filter"
                type="button"
              >
                ×
              </button>
            </span>
          )}
          {filters.account_id && (
            <span style={badgeStyles}>
              Account: {availableAccounts.find(a => a.id === filters.account_id)?.name || filters.account_id}
              <button
                onClick={() => onFiltersChange({ ...filters, account_id: undefined })}
                style={badgeRemoveStyles}
                aria-label="Remove account filter"
                type="button"
              >
                ×
              </button>
            </span>
          )}
          {filters.date_from && (
            <span style={badgeStyles}>
              From: {filters.date_from}
              <button
                onClick={() => onFiltersChange({ ...filters, date_from: undefined })}
                style={badgeRemoveStyles}
                aria-label="Remove date from filter"
                type="button"
              >
                ×
              </button>
            </span>
          )}
          {filters.date_to && (
            <span style={badgeStyles}>
              To: {filters.date_to}
              <button
                onClick={() => onFiltersChange({ ...filters, date_to: undefined })}
                style={badgeRemoveStyles}
                aria-label="Remove date to filter"
                type="button"
              >
                ×
              </button>
            </span>
          )}
        </div>
      )}
    </div>
  );
};

// Styles
const containerStyles: React.CSSProperties = {
  display: 'flex',
  flexDirection: 'column',
  gap: '12px',
  padding: '12px 16px',
  backgroundColor: '#f8fafc',
  borderBottom: '1px solid #e2e8f0'
};

const filtersRowStyles: React.CSSProperties = {
  display: 'flex',
  flexWrap: 'wrap',
  alignItems: 'flex-end',
  gap: '12px'
};

const filterGroupStyles: React.CSSProperties = {
  display: 'flex',
  flexDirection: 'column',
  gap: '4px',
  minWidth: '140px'
};

const labelStyles: React.CSSProperties = {
  fontSize: '12px',
  fontWeight: 500,
  color: '#475569'
};

const selectStyles: React.CSSProperties = {
  padding: '8px 12px',
  fontSize: '14px',
  border: '1px solid #e2e8f0',
  borderRadius: '6px',
  backgroundColor: '#ffffff',
  color: '#1e293b',
  cursor: 'pointer',
  minWidth: '140px'
};

const dateInputStyles: React.CSSProperties = {
  padding: '8px 12px',
  fontSize: '14px',
  border: '1px solid #e2e8f0',
  borderRadius: '6px',
  backgroundColor: '#ffffff',
  color: '#1e293b',
  minWidth: '140px'
};

const clearButtonContainerStyles: React.CSSProperties = {
  display: 'flex',
  alignItems: 'flex-end'
};

const clearButtonStyles: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  padding: '8px 12px',
  fontSize: '13px',
  fontWeight: 500,
  color: '#64748b',
  backgroundColor: '#ffffff',
  border: '1px solid #e2e8f0',
  borderRadius: '6px',
  cursor: 'pointer',
  transition: 'background-color 0.2s'
};

const badgesContainerStyles: React.CSSProperties = {
  display: 'flex',
  flexWrap: 'wrap',
  gap: '8px'
};

const badgeStyles: React.CSSProperties = {
  display: 'inline-flex',
  alignItems: 'center',
  gap: '4px',
  padding: '4px 8px',
  fontSize: '12px',
  fontWeight: 500,
  color: '#475569',
  backgroundColor: '#e2e8f0',
  borderRadius: '4px'
};

const badgeRemoveStyles: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  width: '16px',
  height: '16px',
  border: 'none',
  backgroundColor: 'transparent',
  color: '#64748b',
  cursor: 'pointer',
  fontSize: '14px',
  fontWeight: 600,
  padding: 0,
  marginLeft: '2px'
};

export default SearchFilters;
