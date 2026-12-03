/**
 * Validation and image-encoding helpers for owner parking location registration & editing.
 */

export function isValidGoogleMapsUrl(value) {
  if (!value || typeof value !== 'string') return false;
  const trimmed = value.trim();
  if (!trimmed) return false;

  try {
    const url = new URL(trimmed);
    if (url.protocol !== 'http:' && url.protocol !== 'https:') return false;

    const host = url.hostname.toLowerCase();
    const path = url.pathname.toLowerCase();

    if (host === 'maps.app.goo.gl') return true;
    if (host === 'goo.gl' && path.startsWith('/maps')) return true;
    if (host === 'maps.google.com' || host.endsWith('.maps.google.com')) return true;
    if ((host === 'google.com' || host === 'www.google.com' || host.endsWith('.google.com')) && path.startsWith('/maps')) {
      return true;
    }
    return false;
  } catch {
    return false;
  }
}

export function readFileAsDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve({
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      name: file.name,
      dataUrl: reader.result,
    });
    reader.onerror = () => reject(new Error(`Failed to read ${file.name}`));
    reader.readAsDataURL(file);
  });
}

export async function readFilesAsDataUrls(fileList) {
  const files = Array.from(fileList || []).filter((f) => f.type.startsWith('image/'));
  return Promise.all(files.map(readFileAsDataUrl));
}
