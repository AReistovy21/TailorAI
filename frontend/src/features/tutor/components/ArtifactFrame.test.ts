import { createElement } from 'react';
import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { ArtifactFrame } from './ArtifactFrame';

function setup() {
  render(createElement(ArtifactFrame, { html: '<p>hi</p>' }));
  fireEvent.click(screen.getByRole('button', { name: 'Esegui' }));
  return screen.getByTitle(/./, { selector: 'iframe' });
}

describe('ArtifactFrame enlarge', () => {
  it('toggles without remounting the iframe, keeps security attributes', () => {
    const iframe = setup();
    const btn = screen.getByRole('button', { name: 'Ingrandisci' });
    expect(btn).toHaveAttribute('aria-pressed', 'false');
    fireEvent.click(btn);
    expect(screen.getByTitle(/./, { selector: 'iframe' })).toBe(iframe);
    expect(screen.getByRole('button', { name: 'Riduci' })).toHaveAttribute('aria-pressed', 'true');
    const root = iframe.closest('[data-enlarged]');
    expect(root).toHaveAttribute('data-enlarged', 'true');
    expect(root?.className).toContain('fixed inset-0');
    expect(document.body.style.overflow).toBe('hidden');
    expect(iframe.getAttribute('sandbox')).toBe('allow-scripts');
    expect(iframe.getAttribute('srcdoc')).toContain('Content-Security-Policy');
  });

  it('Escape restores, unlocks scroll and keeps focus on the button', () => {
    const iframe = setup();
    fireEvent.click(screen.getByRole('button', { name: 'Ingrandisci' }));
    fireEvent.keyDown(document, { key: 'Escape' });
    expect(iframe.closest('[data-enlarged]')).toHaveAttribute('data-enlarged', 'false');
    expect(document.body.style.overflow).toBe('');
    expect(screen.getByRole('button', { name: 'Ingrandisci' })).toHaveFocus();
  });
});
