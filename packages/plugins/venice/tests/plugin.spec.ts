/**
 * Venice Plugin Tests
 * 
 * Test suite for the Venice.ai Paperclip plugin
 */

import { describe, it, expect, beforeEach } from 'vitest';
import { VeniceClient } from '../src/lib/venice-client.js';
import { formatModelName, estimateTokenCount, debounce } from '../src/lib/utils.js';

describe('VeniceClient', () => {
  const mockConfig = {
    apiKey: 'test_api_key',
    baseUrl: 'https://api.venice.ai/api/v1',
    defaultModel: 'llama-3.3-70b',
  };

  it('should initialize with config', () => {
    const client = new VeniceClient(mockConfig);
    expect(client).toBeDefined();
    expect(client.getRateLimitInfo()).toBeNull();
  });
});

describe('Utils', () => {
  describe('formatModelName', () => {
    it('should format model IDs nicely', () => {
      expect(formatModelName('llama-3.3-70b')).toBe('Llama 3.3 70b');
      expect(formatModelName('gpt-4-turbo')).toBe('Gpt 4 Turbo');
    });
  });

  describe('estimateTokenCount', () => {
    it('should estimate tokens correctly', () => {
      expect(estimateTokenCount('hello world')).toBe(3); // 11 chars / 4 = 2.75 -> 3
      expect(estimateTokenCount('')).toBe(0);
    });
  });

  describe('debounce', () => {
    it('should debounce function calls', async () => {
      let callCount = 0;
      const fn = () => { callCount++; };
      const debounced = debounce(fn, 50);

      debounced();
      debounced();
      debounced();

      expect(callCount).toBe(0);
      await new Promise(r => setTimeout(r, 100));
      expect(callCount).toBe(1);
    });
  });
});

describe('Plugin Manifest', () => {
  it('should have required fields', async () => {
    const { default: manifest } = await import('../src/manifest.js');
    expect(manifest.name).toBe('@paperclipai/plugin-venice');
    expect(manifest.version).toBe('0.1.0');
    expect(manifest.capabilities).toBeDefined();
  });
});
