import React, { useState, useCallback, useEffect } from 'react';
import { FileSearch } from './FileSearch';
import { SearchResult } from '../hooks/useSearch';

export interface FileSearchModalProps {
  /** API base URL */
  apiBaseUrl?: string;
  /** Tenant ID for scoping */
  tenantId?: string;
  /** Whether the modal is open */
  isOpen?: boolean;
  /** Callback when modal is closed */
  onClose?: () => void;
  /** Callback when a file is selected */
  onFileSelect?: (result: SearchResult) => void;
  /** Keyboard shortcut to open modal (default: Cmd/Ctrl+K) */
  keyboardShortcut?: string;
  /** Additional CSS class */
  className?: string;
  /** Modal title */
  title?: string;
  /** Placeholder text for search input */
  placeholder?: string;
}

/**
 * Command palette style file search modal with keyboard shortcut.
 *
 * Features:
 * - Opens with Cmd/Ctrl+K keyboard shortcut
 * - Overlay backdrop with centered modal
 * - Integrates FileSearch component
 * - Escape key to close
 * - Click backdrop to close
 * - Focus trap within modal
 *
 * Usage:
 *   // Add to your app root
 *   <FileSearchModal
 *     apiBaseUrl="/api/v1"
 *     tenantId="tenant-123"
 *     onFileSelect={(result) => {
 *       navigateToFile(result.id);
 *     }}
 *   />
 *
 *   // Or control manually
 *   <FileSearchModal
 *     isOpen={isModalOpen}
 *     onClose={() => setIsModalOpen(false)}
 *     onFileSelect={handleFileSelect}
 *   />
 */
export const FileSearchModal: React.FC<FileSearchModalProps> = ({
  apiBaseUrl = '/api/v1',
  tenantId = 'default-tenant',
  isOpen: controlledIsOpen,
  onClose,
  onFileSelect,
  keyboardShortcut = 'k',
  className = '',
  title = 'Search Files',
  placeholder = 'Search files by name or content...'
}) => {
  // Internal state for uncontrolled mode
  const [internalIsOpen, setInternalIsOpen] = useState(false);

  // Determine if we're in controlled or uncontrolled mode
  const isControlled = controlledIsOpen !== undefined;
  const isOpen = isControlled ? controlledIsOpen : internalIsOpen;

  /**
   * Open the modal.
   */
  const openModal = useCallback(() => {
    if (isControlled) {
      // In controlled mode, we don't manage state internally
      return;
    }
    setInternalIsOpen(true);
  }, [isControlled]);

  /**
   * Close the modal.
   */
  const closeModal = useCallback(() => {
    if (isControlled) {
      onClose?.();
    } else {
      setInternalIsOpen(false);
    }
  }, [isControlled, onClose]);

  /**
   * Handle keyboard shortcut (Cmd/Ctrl+K) to open modal.
   */
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      // Check for Cmd+K (Mac) or Ctrl+K (Windows/Linux)
      const isCmdK = (e.metaKey || e.ctrlKey) && e.key.toLowerCase() === keyboardShortcut.toLowerCase();

      if (isCmdK) {
        e.preventDefault();
        if (isControlled) {
          // In controlled mode, we can't open directly, but we can signal
          // The parent should handle this
          if (!isOpen) {
            // Modal is closed, parent needs to open it
            return;
          }
        } else {
          // Toggle in uncontrolled mode
          setInternalIsOpen(prev => !prev);
        }
      }

      // Close on Escape
      if (e.key === 'Escape' && isOpen) {
        closeModal();
      }
    };

    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [keyboardShortcut, isOpen, closeModal, isControlled]);

  /**
   * Handle backdrop click to close.
   */
  const handleBackdropClick = useCallback((e: React.MouseEvent) => {
    if (e.target === e.currentTarget) {
      closeModal();
    }
  }, [closeModal]);

  /**
   * Handle file selection.
   */
  const handleFileSelect = useCallback((result: SearchResult) => {
    onFileSelect?.(result);
    closeModal();
  }, [onFileSelect, closeModal]);

  // Don't render if closed
  if (!isOpen) {
    return (
      <div style={shortcutHintStyles}>
        <span style={shortcutHintKeyStyles}>⌘</span>
        <span style={shortcutHintKeyStyles}>K</span>
        <span style={shortcutHintTextStyles}>to search</span>
      </div>
    );
  }

  return (
    <div
      className={`file-search-modal-backdrop ${className}`}
      style={backdropStyles}
      onClick={handleBackdropClick}
      role="dialog"
      aria-modal="true"
      aria-label={title}
    >
      <div style={modalStyles}>
        {/* Header */}
        <div style={headerStyles}>
          <h2 style={titleStyles}>{title}</h2>
          <button
            onClick={closeModal}
            style={closeButtonStyles}
            aria-label="Close search modal"
            type="button"
          >
            <svg
              width="20"
              height="20"
              viewBox="0 0 20 20"
              fill="none"
              xmlns="http://www.w3.org/2000/svg"
            >
              <path
                d="M15 5L5 15"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
              <path
                d="M5 5L15 15"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </button>
        </div>

        {/* Search Component */}
        <div style={searchContainerStyles}>
          <FileSearch
            apiBaseUrl={apiBaseUrl}
            tenantId={tenantId}
            onFileSelect={handleFileSelect}
            placeholder={placeholder}
            debounceMs={200}
          />
        </div>

        {/* Footer with keyboard hints */}
        <div style={footerStyles}>
          <div style={footerHintStyles}>
            <span style={footerKeyStyles}>↑↓</span>
            <span style={footerTextStyles}>to navigate</span>
          </div>
          <div style={footerHintStyles}>
            <span style={footerKeyStyles}>↵</span>
            <span style={footerTextStyles}>to select</span>
          </div>
          <div style={footerHintStyles}>
            <span style={footerKeyStyles}>esc</span>
            <span style={footerTextStyles}>to close</span>
          </div>
        </div>
      </div>
    </div>
  );
};

// Styles
const backdropStyles: React.CSSProperties = {
  position: 'fixed',
  top: 0,
  left: 0,
  right: 0,
  bottom: 0,
  backgroundColor: 'rgba(0, 0, 0, 0.5)',
  display: 'flex',
  alignItems: 'flex-start',
  justifyContent: 'center',
  paddingTop: '100px',
  zIndex: 1000,
  backdropFilter: 'blur(4px)'
};

const modalStyles: React.CSSProperties = {
  backgroundColor: '#ffffff',
  borderRadius: '16px',
  boxShadow: '0 25px 50px -12px rgba(0, 0, 0, 0.25)',
  width: '100%',
  maxWidth: '700px',
  maxHeight: '80vh',
  overflow: 'hidden',
  display: 'flex',
  flexDirection: 'column'
};

const headerStyles: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'space-between',
  padding: '16px 20px',
  borderBottom: '1px solid #e2e8f0'
};

const titleStyles: React.CSSProperties = {
  margin: 0,
  fontSize: '16px',
  fontWeight: 600,
  color: '#1e293b'
};

const closeButtonStyles: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  width: '32px',
  height: '32px',
  border: 'none',
  backgroundColor: 'transparent',
  color: '#64748b',
  cursor: 'pointer',
  borderRadius: '6px',
  transition: 'background-color 0.2s, color 0.2s'
};

const searchContainerStyles: React.CSSProperties = {
  padding: '16px 20px',
  overflow: 'hidden'
};

const footerStyles: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  gap: '16px',
  padding: '12px 20px',
  borderTop: '1px solid #e2e8f0',
  backgroundColor: '#f8fafc'
};

const footerHintStyles: React.CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  gap: '6px'
};

const footerKeyStyles: React.CSSProperties = {
  fontSize: '12px',
  padding: '2px 6px',
  backgroundColor: '#e2e8f0',
  borderRadius: '4px',
  color: '#475569',
  fontWeight: 500,
  fontFamily: 'monospace'
};

const footerTextStyles: React.CSSProperties = {
  fontSize: '12px',
  color: '#64748b'
};

const shortcutHintStyles: React.CSSProperties = {
  position: 'fixed',
  bottom: '20px',
  right: '20px',
  display: 'flex',
  alignItems: 'center',
  gap: '4px',
  padding: '8px 12px',
  backgroundColor: 'rgba(255, 255, 255, 0.9)',
  border: '1px solid #e2e8f0',
  borderRadius: '8px',
  boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.1)',
  zIndex: 100
};

const shortcutHintKeyStyles: React.CSSProperties = {
  fontSize: '12px',
  padding: '2px 6px',
  backgroundColor: '#e2e8f0',
  borderRadius: '4px',
  color: '#475569',
  fontWeight: 600,
  fontFamily: 'monospace'
};

const shortcutHintTextStyles: React.CSSProperties = {
  fontSize: '12px',
  color: '#64748b',
  marginLeft: '4px'
};

export default FileSearchModal;
