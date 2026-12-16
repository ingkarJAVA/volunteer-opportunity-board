// Student 4: Same-origin Fetch client and tab-scoped session persistence.
'use strict';
const API = (() => {
  const key = 'voluntr.access_token';
  let token = null;
  try { token = sessionStorage.getItem(key); } catch { /* Storage unavailable. */ }

  class ApiError extends Error {
    constructor(message, status = 0) {
      super(message);
      this.name = 'ApiError';
      this.status = status;
    }
  }

  function setToken(value) {
    token = value || null;
    try {
      if (token) sessionStorage.setItem(key, token);
      else sessionStorage.removeItem(key);
    } catch { /* The in-memory session still works. */ }
  }

  async function request(path, { method = 'GET', data, auth = true, signal } = {}) {
    const sentToken = auth ? token : null;
    const headers = { Accept: 'application/json' };
    if (data !== undefined) headers['Content-Type'] = 'application/json';
    if (sentToken) headers.Authorization = 'Bearer ' + sentToken;
    let response;
    try {
      response = await fetch(path, {
        method, headers, signal, cache: 'no-store',
        body: data === undefined ? undefined : JSON.stringify(data)
      });
    } catch (error) {
      if (error.name === 'AbortError') throw error;
      throw new ApiError('Cannot connect to the server. Check your connection and try again.');
    }
    let body = null;
    if (response.status !== 204) {
      try { body = await response.json(); } catch { /* Non-JSON error response. */ }
    }
    if (!response.ok) {
      if (response.status === 401 && sentToken && sentToken === token) {
        setToken(null);
        window.dispatchEvent(new Event('voluntr:session-expired'));
      }
      const detail = body?.detail;
      const message = Array.isArray(detail)
        ? detail.map(item => {
            const field = item.loc?.at(-1);
            return (field ? field + ': ' : '') + (item.msg || 'Invalid input');
          }).join(' · ')
        : typeof detail === 'string' ? detail : 'Request failed (' + response.status + '). Please try again.';
      throw new ApiError(message, response.status);
    }
    if (response.status !== 204 && body === null) {
      throw new ApiError('The server returned an unexpected response.', response.status);
    }
    return body;
  }

  return { request, setToken, hasToken: () => Boolean(token), ApiError };
})();
