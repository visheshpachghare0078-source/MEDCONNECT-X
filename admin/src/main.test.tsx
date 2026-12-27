import { act, fireEvent, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import '@testing-library/jest-dom/vitest';

it('lets an MFA-authenticated administrator review a privacy request', async () => {
  const user = userEvent.setup();
  document.body.innerHTML = '<div id="root"></div>';
  let requestStatus = 'received';
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    let payload: unknown = {};
    if (url.endsWith('/login')) {
      payload = {
        access_token: 'test-admin-token',
        user: { id: 'admin-1', email: 'admin@example.test', full_name: 'Test Admin', role: 'admin' },
      };
    } else if (url.includes('/admin/doctor-verifications')) {
      payload = [];
    } else if (url.includes('/admin/privacy-requests?')) {
      payload = [{
        id: 'request-1',
        user_id: 'patient-1',
        user_email: 'patient@example.test',
        user_display_name: 'Test Patient',
        request_type: 'access',
        status: requestStatus,
        created_at: '2026-10-21T10:00:00Z',
        updated_at: '2026-10-21T10:00:00Z',
        resolved_at: null,
        reviewer_user_id: null,
        description: 'Need a copy of my 2026 visit history',
      }];
    } else if (url.endsWith('/admin/privacy-requests/request-1')) {
      requestStatus = JSON.parse(String(init?.body)).status as string;
      payload = { id: 'request-1', request_type: 'access', status: requestStatus };
    }
    return {
      ok: true,
      status: 200,
      json: async () => payload,
    } as Response;
  });
  vi.stubGlobal('fetch', fetchMock);

  await act(async () => {
    await import('./main');
  });

  fireEvent.change(screen.getByLabelText('Email address'), { target: { value: 'admin@example.test' } });
  fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'test-password' } });
  fireEvent.change(screen.getByLabelText('Authenticator code'), { target: { value: '123456' } });
  fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));

  await screen.findByRole('heading', { name: 'Doctor verification' });
  await user.tab();
  expect(screen.getByRole('link', { name: 'Skip to main content' })).toHaveFocus();
  await user.keyboard('{Enter}');
  expect(window.location.hash).toBe('#main-content');
  fireEvent.click(screen.getByRole('button', { name: 'Privacy requests' }));
  expect(await screen.findByText(
    (_, element) => element?.textContent === 'Test Patient · patient-1',
  )).toBeInTheDocument();
  expect(
    screen.getByText(/Request a portable copy of the personal data stored in the user account/),
  ).toBeInTheDocument();
  expect(
    screen.getByText(/Need a copy of my 2026 visit history/),
  ).toBeInTheDocument();
  fireEvent.click(await screen.findByRole('button', { name: 'Start review' }));
  expect(await screen.findByRole('button', { name: 'Decline' })).toBeInTheDocument();
  expect(fetchMock).toHaveBeenCalledWith(
    expect.stringContaining('/admin/privacy-requests/request-1'),
    expect.objectContaining({
      method: 'PATCH',
      headers: expect.objectContaining({ Authorization: 'Bearer test-admin-token' }),
    }),
  );
  await waitFor(() => expect(requestStatus).toBe('in_review'));
});
