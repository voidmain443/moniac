/* moniac studio · the local moniac server that served the page. */
import { tables } from './format.js';

// The server writes its token and the page language into <meta> tags: the page runs no
// inline script, so its Content-Security-Policy can allow the studio's own files alone.
export const setting = (name) => document.querySelector(`meta[name="moniac-${name}"]`)?.content || '';

export async function api(path, body) {
  const opt = { headers: { 'X-Moniac-Token': setting('token') } };
  if (body !== undefined) {
    opt.method = 'POST';
    opt.headers['Content-Type'] = 'application/json';
    opt.body = JSON.stringify(body);
  }
  const res = await fetch(path, opt);
  let data;
  try {
    data = tables(await res.json()); // looked up by the names of a model
  } catch (e) {
    data = { error: res.statusText };
  }
  if (!res.ok) throw new Error(data.error || res.statusText);
  return data;
}
