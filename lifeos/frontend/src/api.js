const BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';
export function token(){ return localStorage.getItem('lifeos_token'); }
export async function api(path, options={}) {
  const headers = {...(options.headers||{})};
  if (!(options.body instanceof FormData)) headers['Content-Type'] = 'application/json';
  if (token()) headers.Authorization = `Bearer ${token()}`;
  const res = await fetch(`${BASE}${path}`, {...options, headers});
  if (!res.ok) {
    const err = await res.json().catch(()=>({detail:'Request failed'}));
    throw new Error(err.detail || 'Request failed');
  }
  return res.status === 204 ? null : res.json();
}
export const post = (path, body) => api(path,{method:'POST',body:JSON.stringify(body)});
