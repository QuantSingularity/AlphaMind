// The API client reports a rejected session (HTTP 401 on a non-auth request)
// here, and App.js signs the user out in response. Same behaviour as the web
// app's SESSION_EXPIRED_EVENT, without the API layer importing the store.
const listeners = new Set();

export const onSessionExpired = (callback) => {
  listeners.add(callback);
  return () => listeners.delete(callback);
};

export const emitSessionExpired = () => {
  listeners.forEach((callback) => callback());
};
