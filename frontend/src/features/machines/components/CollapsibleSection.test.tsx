import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { CollapsibleSection } from './CollapsibleSection';

describe('CollapsibleSection', () => {
  it('starts open and hides and shows its content from the heading button', async () => {
    const user = userEvent.setup();
    render(
      <CollapsibleSection headingId="h" heading="Engines" subtitle="Installed">
        <p>Engine card</p>
      </CollapsibleSection>,
    );
    const toggle = screen.getByRole('button', { name: 'Engines' });
    expect(toggle).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByText('Engine card')).toBeVisible();

    await user.click(toggle);
    expect(toggle).toHaveAttribute('aria-expanded', 'false');
    expect(screen.getByText('Engine card')).not.toBeVisible();

    await user.click(toggle);
    expect(screen.getByText('Engine card')).toBeVisible();
  });
});
