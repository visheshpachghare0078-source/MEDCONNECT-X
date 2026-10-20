import http from 'k6/http';
import { check, sleep } from 'k6';

const baseUrl = (__ENV.API_BASE_URL || 'http://127.0.0.1:8000/api/v1').replace(/\/+$/, '');
const allowNonLoopback = __ENV.ALLOW_NON_LOOPBACK === '1';
const localTarget = /^https?:\/\/(localhost|127\.0\.0\.1|\[::1\])(?::\d+)?\//.test(`${baseUrl}/`);

if (!localTarget && !allowNonLoopback) {
  throw new Error('Refusing a non-local target. Set ALLOW_NON_LOOPBACK=1 only for an explicitly approved test environment.');
}

export const options = {
  stages: [
    { duration: '1m', target: 10 },
    { duration: '3m', target: 25 },
    { duration: '1m', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<1000'],
  },
};

export default function () {
  const headers = __ENV.ACCESS_TOKEN
    ? { Authorization: `Bearer ${__ENV.ACCESS_TOKEN}` }
    : {};
  const health = http.get(`${baseUrl}/health`, { tags: { route: 'health' } });
  check(health, {
    'health endpoint returns 200': (response) => response.status === 200,
    'health response is bounded': (response) => response.body.length < 16384,
  });

  const doctors = http.get(`${baseUrl}/doctors?limit=25`, {
    headers,
    tags: { route: 'doctor_directory' },
    // Anonymous runs intentionally exercise the authentication boundary; k6
    // should not count the expected 401 as a failed HTTP request.
    responseCallback: http.expectedStatuses(200, 401, 422),
  });
  check(doctors, {
    'doctor directory returns a controlled response': (response) =>
      [200, 401, 422].includes(response.status),
    'doctor response is bounded': (response) => response.body.length < 262144,
  });
  sleep(1);
}
