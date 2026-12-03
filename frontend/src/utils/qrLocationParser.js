/**
 * Strictly parses a scanned QR payload or manual location code.
 * Expected QR format: https://<app-domain>/location/<locationId>
 * Never opens or redirects to arbitrary external URLs; only returns locationId.
 */
const LOCATION_ID_PATTERN = /^[a-zA-Z0-9_-]{3,48}$/;

export function parseLocationQr(rawValue) {
  if (!rawValue || typeof rawValue !== 'string') {
    return { valid: false, error: 'Empty QR code.' };
  }

  const trimmed = rawValue.trim();

  // Direct manual location code (e.g. loc_mys_01)
  if (!trimmed.includes('/') && !trimmed.includes(':')) {
    if (LOCATION_ID_PATTERN.test(trimmed)) {
      return { valid: true, locationId: trimmed };
    }
    return { valid: false, error: 'Invalid location code format.' };
  }

  // Relative path (/location/<locationId>)
  if (trimmed.startsWith('/location/')) {
    const candidate = trimmed.slice('/location/'.length).split(/[?#]/)[0].replace(/\/+$/, '');
    if (LOCATION_ID_PATTERN.test(candidate)) {
      return { valid: true, locationId: candidate };
    }
    return { valid: false, error: 'Invalid location ID in QR code.' };
  }

  // Full URL: https://<app-domain>/location/<locationId>
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol !== 'https:' && parsed.protocol !== 'http:') {
      return { valid: false, error: 'Unsupported QR code protocol.' };
    }

    const configuredDomain = import.meta?.env?.VITE_APP_DOMAIN;
    if (configuredDomain) {
      try {
        const expectedHost = new URL(
          configuredDomain.startsWith('http') ? configuredDomain : `https://${configuredDomain}`
        ).host;
        const currentHost = typeof window !== 'undefined' ? window.location.host : '';
        if (parsed.host !== expectedHost && parsed.host !== currentHost) {
          return {
            valid: false,
            error: 'This QR code belongs to an unrecognized domain and was blocked for safety.',
          };
        }
      } catch {
        // Ignore malformed env domain and fall back to path validation
      }
    }

    const match = parsed.pathname.match(/^\/location\/([a-zA-Z0-9_-]{3,48})\/?$/);
    if (!match) {
      return {
        valid: false,
        error: 'Invalid QR code. Scan an official PRAKit parking location QR.',
      };
    }

    return { valid: true, locationId: match[1] };
  } catch {
    return {
      valid: false,
      error: 'Unrecognized QR format. Please scan a PRAKit parking location QR.',
    };
  }
}
